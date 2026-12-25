"""What was checked, what each card says, and how much T matters."""
from html import escape

from firstdoor import engine
from firstdoor.mapview import estimate_note

SENSITIVITY_T = (10, 15, 20)
_MARK = {"yes": "yes", "no": "no", "unknown": "?"}
_HEADS = (("emergency", "Emergency"), ("ct", "CT"), ("neuro", "Neurosurgeon"),
          ("ortho", "Orthopaedic"), ("surgeon", "Surgeon"))
_CATEGORY = {"airway_bleeding": "Breathing or bleeding", "head": "Head, not fully awake",
             "fracture": "Broken bone, awake", "unsure": "Not sure"}


def _status(h, cfg):
    if h.checked_on is None:
        return "never checked"
    if engine.is_stale(h, cfg):
        return f"{h.checked_on} (too old, not used)"
    return str(h.checked_on)


def _capabilities(hospitals, cfg):
    head = "".join(f"<th>{t}<br>day / night</th>" for _, t in _HEADS)
    rows = []
    for h in hospitals:
        cells = "".join(f"<td>{_MARK[h.capability(c, 'day')]} / "
                        f"{_MARK[h.capability(c, 'night')]}</td>" for c, _ in _HEADS)
        old = ' class="old"' if engine.is_stale(h, cfg) else ""
        rows.append(f"<tr{old}><td>{escape(h.name)}</td>{cells}<td>{_MARK[h.blood]}</td>"
                    f"<td>{_MARK[h.pmrahat_designated]}</td><td>{_status(h, cfg)}</td></tr>")
    return (f"<table><tr><th>Hospital</th>{head}<th>Blood</th><th>PM RAHAT</th>"
            f"<th>Checked on</th></tr>{''.join(rows)}</table>")


def _cell(rec, names):
    if rec.primary is None:
        return "Call 112 (nothing checked nearby)"
    text = f"{escape(names[rec.primary.id])}, {rec.primary.minutes:.0f} min"
    if rec.next_door:
        text += (f"<br><small>then: {escape(names[rec.next_door.id])}, "
                 f"{rec.next_door.minutes:.0f} min</small>")
    if rec.backup:
        text += f"<br><small>if closed: {escape(names[rec.backup.id])}</small>"
    return text


def page(stands, hospitals, table, cfg, synthetic):
    """out/tables.html"""
    names = {h.id: h.name for h in hospitals}
    routable = [h for h in hospitals if h.lat is not None and h.lon is not None]
    parts = ['<!doctype html><meta charset="utf-8"><title>Hospitals and destinations</title>'
             "<style>body{font:14px 'Segoe UI',sans-serif;margin:16px}"
             "table{border-collapse:collapse;margin-bottom:24px}td,th{border:1px solid #555;"
             "padding:4px 8px;text-align:left;vertical-align:top}tr.old{color:#777}"
             "</style>"]
    if synthetic:
        parts.append("<p><b>SYNTHETIC data. Invented, not findings.</b></p>")
    note = estimate_note(table, [s.id for s in stands], hospitals)
    if note:
        parts.append(f"<p><b>{note}</b></p>")
    parts += [f"<h1>What was checked, as at {cfg.as_of}</h1>", _capabilities(hospitals, cfg),
              "<h1>Where each stand sends each injury</h1>"]
    for stand in stands:
        rows = []
        for category in engine.CARD_ROWS:
            cells = "".join(
                "<td>" + _cell(engine.recommend(stand.id, category, period, routable, table,
                                                cfg), names) + "</td>"
                for period in ("day", "night"))
            rows.append(f"<tr><th>{_CATEGORY[category]}</th>{cells}</tr>")
        parts.append(f"<h2>{escape(stand.name)}</h2><table><tr><th>Injury</th><th>Day</th>"
                     f"<th>Night</th></tr>{''.join(rows)}</table>")
    return "".join(parts)


def sensitivity(stands, hospitals, table, cfg, synthetic):
    """out/sensitivity.md: the head-injury destination at T = 10, 15 and 20."""
    names = {h.id: h.name for h in hospitals}
    routable = [h for h in hospitals if h.lat is not None and h.lon is not None]
    lines = ["# Head injury: does the destination change with T?", ""]
    if synthetic:
        lines += ["**SYNTHETIC data. Invented, not findings.**", ""]
    lines += ["| Stand | When | " + " | ".join(f"T = {T}" for T in SENSITIVITY_T) + " |",
              "| --- | --- |" + " --- |" * len(SENSITIVITY_T)]
    changed = total = 0
    for stand in stands:
        for period in ("day", "night"):
            cells = []
            for T in SENSITIVITY_T:
                r = engine.recommend(stand.id, "head", period, routable, table, cfg, T)
                if r.primary is None:
                    cells.append("call 112")
                    continue
                text = names[r.primary.id]
                if r.next_door:
                    text += f" (then {names[r.next_door.id]})"
                cells.append(text)
            total += 1
            changed += len(set(cells)) > 1
            lines.append(f"| {stand.name} | {period} | " + " | ".join(cells) + " |")
    lines += ["", f"The destination depends on T in {changed} of {total} stand and time cases. "
                  "A doctor should set T."]
    note = estimate_note(table, [s.id for s in stands], hospitals)
    if note:
        lines += ["", note]
    return "\n".join(lines) + "\n"
