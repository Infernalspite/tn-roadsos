"""Survey answers against the destination rule.

The report never names a hospital, so it can be shared as it is.
"""
import re
from dataclasses import dataclass
from statistics import mean, median

from firstdoor import data, engine

PHASES = ("baseline", "with_card", "recall")
SENSITIVITY_T = (10, 15, 20)
KILL_LINE = 0.80
_VISIT = re.compile(r"^(.+-\d{3,})-[123]$")  # ids written by the survey page
_NEEDS = {"airway_bleeding": ("emergency",), "head": ("emergency", "ct", "neuro"),
          "fracture": ("emergency", "ortho")}


@dataclass
class Scored:
    phase: str
    category: str
    period: str
    stand_id: str
    visit: "str | None"
    had_card: str
    outcome: str                 # right, wrong or unverified
    dont_know: bool = False
    capable: bool = False
    minutes_lost: "float | None" = None
    seconds: "float | None" = None
    unconfirmed: bool = False    # wrong only because the capability is unknown or expired
    untimed: bool = False


def _category(row, where):
    category = row.get("category") or ""
    if not category:
        number = row.get("scenario_id", "")[-1:]
        category = {"1": "head", "2": "airway_bleeding", "3": "fracture"}.get(number, "")
    if category not in engine.CATEGORIES:
        raise data.DataError(f"{where}: category must be one of {', '.join(engine.CATEGORIES)}")
    return category


def score_rows(rows, stand_ids, hospitals, table, cfg, T=None):
    routable = [h for h in hospitals if h.lat is not None and h.lon is not None]
    known = {h.id: h for h in routable}
    out = []
    for number, row in enumerate(rows, 2):
        rid = row.get("response_id") or ""
        where = f"survey answer {rid or f'on row {number}'}"
        phase = row.get("phase", "").lower()
        if phase not in PHASES:
            raise data.DataError(f"{where}: phase must be baseline, with_card or recall")
        stand = row.get("stand_id", "")
        if stand not in stand_ids:
            raise data.DataError(f"{where}: stand '{stand}' is not in stands.csv")
        category = _category(row, where)
        clock = row.get("time", "")
        period = data.period_of(clock) if clock else "day"
        try:
            seconds = float(row["seconds"]) if row.get("seconds") else None
        except ValueError:
            seconds = None
        visit = _VISIT.match(rid)
        s = Scored(phase, category, period, stand, visit.group(1) if visit else None,
                   row.get("had_card_before", "").lower(), "unverified",
                   seconds=seconds, untimed=not clock)
        out.append(s)

        named = row.get("named_hospital_id", "")
        ok = engine.acceptable(stand, category, period, routable, table, cfg, T)
        if not ok:
            continue  # nothing checked nearby, so there is nothing to compare with
        if named == "dont_know":
            s.outcome, s.dont_know = "wrong", True
            continue
        h = known.get(named)
        if h is None or h.checked_on is None:
            continue  # 'other', blank, or never phoned
        s.capable = named in engine.right_capability(category, period, routable, cfg)
        s.outcome = "right" if named in ok else "wrong"
        if not s.capable:
            s.minutes_lost = engine.minutes_lost(stand, named, category, period, routable,
                                                 table, cfg)
            values = [h.capability(c, period) for c in _NEEDS[category]]
            s.unconfirmed = engine.is_stale(h, cfg) or ("unknown" in values and "no" not in values)
    return out


def _share(hits, total):
    return f"{hits}/{total} ({hits * 100 / total:.0f}%)" if total else "not tested"


def _accuracy(items):
    scored = [s for s in items if s.outcome != "unverified"]
    return _share(sum(s.outcome == "right" for s in scored), len(scored))


def _table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)]
    return lines + ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]


def _phase_row(phase, items):
    if not items:
        return [phase, 0] + ["not tested"] * 7
    scored = [s for s in items if s.outcome != "unverified"]
    seconds = [s.seconds for s in items if s.seconds is not None]
    visits = {s.visit for s in items}
    return [phase, len(items), len(scored), len(items) - len(scored), _accuracy(items),
            _share(sum(s.capable for s in scored), len(scored)),
            sum(s.dont_know for s in items),
            f"{median(seconds):.1f}" if seconds else "not recorded",
            "not recorded" if None in visits else len(visits)]


def report(rows, stands, hospitals, table, cfg, synthetic):
    """Markdown for out/results.md. stands maps id to name."""
    scored = score_rows(rows, set(stands), hospitals, table, cfg)
    by_phase = {p: [s for s in scored if s.phase == p] for p in PHASES}
    lines = ["# Driver survey results", ""]
    if synthetic:
        lines += ["**SYNTHETIC data. These numbers are invented and are not findings.**", ""]
    lines += [f"{len(scored)} answers. Scored as at {cfg.as_of} with T = {cfg.T_minutes} min, "
              f"nearest tolerance {cfg.nearest_tolerance_minutes} min, fracture tolerance "
              f"{cfg.fracture_tolerance_minutes} min.", "",
              "## By visit", ""]
    lines += _table(["Visit", "Answers", "Scored", "Unverified", "First-Door Accuracy",
                     "Capability only", "Don't know", "Median seconds", "Driver visits"],
                    [_phase_row(p, by_phase[p]) for p in PHASES])

    lines += ["", "## Next-day recall, by whether the driver had received a card", ""]
    lines += _table(["Had a card", "First-Door Accuracy"],
                    [[had, _accuracy([s for s in by_phase["recall"] if s.had_card == had])]
                     for had in ("yes", "no")])

    lines += ["", "## By injury", ""]
    lines += _table(["Injury", *PHASES],
                    [[c, *[_accuracy([s for s in by_phase[p] if s.category == c])
                           for p in PHASES]] for c in engine.CATEGORIES])

    lines += ["", "## By time of day", ""]
    for period, label in (("day", "Day (08:00 to 20:00)"), ("night", "Night (20:00 to 08:00)")):
        items = [s for s in scored if s.period == period]
        parts = ", ".join(f"{p} {_accuracy([s for s in items if s.phase == p])}"
                          for p in PHASES)
        lines.append(f"- {label}: {parts if items else 'not tested'}")

    lines += ["", "## By stand", ""]
    lines += _table(["Stand", *PHASES],
                    [[name, *[_accuracy([s for s in by_phase[p] if s.stand_id == sid])
                              for p in PHASES]] for sid, name in stands.items()])

    lines += ["", "## Does the result hang on T?", ""]
    other = {T: score_rows(rows, set(stands), hospitals, table, cfg, T) for T in SENSITIVITY_T}
    lines += _table(["T (min)", *PHASES],
                    [[T, *[_accuracy([s for s in other[T] if s.phase == p]) for p in PHASES]]
                     for T in SENSITIVITY_T])

    lines += ["", "## Estimated minutes lost", "",
              "Answers naming a hospital that could not treat the injury, where one that could "
              "was known. Waiting at the wrong hospital is ignored, so this is a low estimate.", ""]
    rows_lost = []
    for p in PHASES:
        lost = [s.minutes_lost for s in by_phase[p] if s.minutes_lost is not None]
        rows_lost.append([p, len(lost)] + ([f"{median(lost):.1f}", f"{mean(lost):.1f}",
                                            f"{max(lost):.1f}"] if lost else ["-"] * 3))
    lines += _table(["Visit", "Answers", "Median", "Mean", "Largest"], rows_lost)

    lines += ["", "## Kill test", ""]
    base = [s for s in by_phase["baseline"] if s.outcome != "unverified"]
    if not base:
        lines.append("Baseline not tested.")
    else:
        hits = sum(s.outcome == "right" for s in base)
        if hits / len(base) >= KILL_LINE:
            lines.append(f"**KILL TEST: baseline accuracy is {_share(hits, len(base))}, at or "
                         "above 80%. The problem is smaller than argued. Cards should go to people "
                         "who do not know the area: highway dhabas, fuel stations, toll plazas.**")
        else:
            lines.append(f"Baseline accuracy is {_share(hits, len(base))}, below the 80% line at "
                         "which this idea would be judged too small.")

    lines += ["", "## Read with these", "",
              f"- {sum(s.outcome == 'unverified' for s in scored)} answers are left out: the "
              "hospital was never phoned, was given as 'other', was blank, or nothing near the "
              "stand is confirmed.",
              f"- {sum(s.unconfirmed for s in scored)} answers count as wrong because the "
              "hospital's capability is unknown or its check has expired, not because it is "
              "confirmed unable.",
              f"- {sum(s.untimed for s in scored)} answers had no time recorded and are scored "
              "as daytime.",
              "- Convenience sample in one area. A stated choice is not behaviour. No crash was "
              "observed. No claim of statistical significance."]
    if any(table.source(sid, h.id) == "estimate" for sid in stands for h in hospitals
           if h.lat is not None and h.lon is not None):
        lines.append("- Some travel times are straight-line estimates, not road times.")
    return "\n".join(lines) + "\n"
