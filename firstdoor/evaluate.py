"""Measuring the detector on labelled clips."""
import statistics
from pathlib import Path

from firstdoor import data

SPLITS = ("tune", "report")
MATCH_BEFORE_S, MATCH_AFTER_S = 2, 10  # an alert this close to the crash counts as caught


def load_clips(listing):
    """Rows of videos/clips.csv: file (beside it), crash_at (blank: no crash), split."""
    listing = Path(listing)
    rows = []
    for row in data.read_rows(listing, ["file", "crash_at", "split"]):
        where = f"{listing.name} row {row['file']}"
        if not (listing.parent / row["file"]).is_file():
            raise data.DataError(f"{where}: no such video beside {listing.name}")
        if row["crash_at"]:
            try:
                float(row["crash_at"])
            except ValueError:
                raise data.DataError(f"{where}: crash_at '{row['crash_at']}' is not seconds")
        row["split"] = row["split"].lower() or "report"
        if row["split"] not in SPLITS:
            raise data.DataError(f"{where}: split '{row['split']}' must be tune or report")
        rows.append(row)
    return rows


def score(clips, results):
    """split -> counts. results maps file name to what video.analyse returned."""
    scores = {}
    for row in clips:
        s = scores.setdefault(row["split"], {
            "crashes": 0, "caught": 0, "missed": [], "delays": [], "false_alarms": 0,
            "quiet_alarms": 0, "quiet_hours": 0.0, "seconds": 0.0})
        result = results[row["file"]]
        s["seconds"] += result["duration"]
        if not row["crash_at"]:
            s["quiet_hours"] += result["duration"] / 3600
            s["quiet_alarms"] += len(result["alerts"])
            s["false_alarms"] += len(result["alerts"])
            continue
        crash = float(row["crash_at"])
        hits = [a for a in result["alerts"]
                if crash - MATCH_BEFORE_S <= a["impact"] <= crash + MATCH_AFTER_S]
        s["crashes"] += 1
        s["false_alarms"] += len(result["alerts"]) - len(hits)
        if hits:
            s["caught"] += 1
            s["delays"].append(round(min(a["raised"] for a in hits) - crash, 1))
        else:
            s["missed"].append(row["file"])
    return scores


def detector_report(scores, fps=None):
    lines = ["# Camera detector", ""]
    if not scores:
        return "\n".join(lines + ["**not tested**: no labelled clips (videos/clips.csv).", ""])
    for split in SPLITS:
        if split not in scores:
            continue
        s = scores[split]
        title = {"tune": "Clips used for tuning (not a result)",
                 "report": "Clips not used for tuning"}[split]
        lines += [f"## {title}", ""]
        if s["crashes"]:
            lines.append(f"- Crashes caught: {s['caught']} of {s['crashes']}")
            lines.append(f"- Missed: {', '.join(s['missed']) or 'none'}")
        else:
            lines.append("- Crashes caught: not tested (no crash clips)")
        if s["delays"]:
            lines.append(f"- Seconds from impact to alert: median "
                         f"{statistics.median(s['delays']):.1f}, "
                         f"from {min(s['delays']):.1f} to {max(s['delays']):.1f}")
        if s["quiet_hours"]:
            lines.append(f"- False alarms on ordinary video: {s['quiet_alarms']} in "
                         f"{s['quiet_hours'] * 60:.1f} min "
                         f"({s['quiet_alarms'] / s['quiet_hours']:.1f} per hour)")
        else:
            lines.append("- False alarms per hour: not tested (no ordinary video)")
        stray = s["false_alarms"] - s["quiet_alarms"]
        if stray:
            lines.append(f"- Other wrong alerts inside crash clips: {stray}")
        lines.append("")
    if fps:
        lines.append(f"Analysed at {fps:g} frames a second.")
    lines.append("Only the videos listed were tried. Night, rain, glare and rural roads count "
                 "as not tested unless such a clip is in the list.")
    return "\n".join(lines) + "\n"
