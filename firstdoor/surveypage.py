"""Builds out/survey.html: one file the volunteers open on a phone."""
import json
from pathlib import Path

from firstdoor.data import SURVEY_COLUMNS


def survey_html(template, stands, hospitals, scenarios, synthetic=False):
    """Only ids, names and landmarks go in, so the page cannot hint at an answer."""
    payload = {
        "stands": [{"id": s.id, "name": s.name} for s in stands],
        "hospitals": [{"id": h.id, "name": h.name, "landmark": h.landmark}
                      for h in sorted(hospitals, key=lambda h: h.name.lower())],
        "scenarios": scenarios,
        "columns": SURVEY_COLUMNS,
        "synthetic": synthetic,
    }
    # "<" is escaped so no name can close the script element.
    blob = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    return Path(template).read_text(encoding="utf-8").replace("__DATA__", blob)


def build_survey(path, *args):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(survey_html(*args), encoding="utf-8")
