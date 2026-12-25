import json
import re
import tempfile
import unittest
from pathlib import Path

from firstdoor import cards, data, surveypage
from firstdoor.data import Stand
from tests.helpers import hospital

ROOT = Path(__file__).resolve().parents[1]


def page(hospitals=None, synthetic=False):
    return surveypage.survey_html(
        ROOT / "app" / "survey_template.html",
        [Stand("S01", "Clock Tower Stand", 12, 77)],
        hospitals or [hospital("H02", name="Zed Hospital", emergency="yes", neuro="yes"),
                      hospital("H01", name="Ace </script> Clinic", emergency="yes")],
        cards.load_strings(ROOT, "en")["scenarios"], synthetic)


def embedded(text):
    found = re.search(r'<script type="application/json" id="data">(.*?)</script>', text, re.S)
    return json.loads(found.group(1))


class SurveyPageTest(unittest.TestCase):
    def test_one_file_with_no_outside_resources(self):
        self.assertIsNone(re.search(r"https?://|<link|\ssrc=|@import", page()))

    def test_carries_names_alphabetically_and_no_capability_data(self):
        inside = embedded(page())
        self.assertEqual([h["name"] for h in inside["hospitals"]],
                         ["Ace </script> Clinic", "Zed Hospital"])
        self.assertEqual(set(inside["hospitals"][0]), {"id", "name", "landmark"})

    def test_nine_scenarios_and_matching_csv_columns(self):
        inside = embedded(page())
        self.assertEqual(sorted(inside["scenarios"]),
                         ["B1", "B2", "B3", "C1", "C2", "C3", "R1", "R2", "R3"])
        self.assertEqual(inside["columns"], data.SURVEY_COLUMNS)


class ExportMergeTest(unittest.TestCase):
    def test_phone_exports_beside_survey_csv_are_read_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            def put(name, *ids):
                data.write_rows(Path(tmp) / name, data.SURVEY_COLUMNS,
                                [{"response_id": i, "stand_id": "S01"} for i in ids])

            put("survey.csv", "a-1")
            put("survey_phone_b.csv", "a-1", "b-1")
            ids = [r["response_id"] for r in data.load_dataset(tmp).survey]
            self.assertEqual(ids, ["a-1", "b-1"])


if __name__ == "__main__":
    unittest.main()
