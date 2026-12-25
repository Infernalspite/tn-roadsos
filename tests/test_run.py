"""The commands on a fresh copy, and the mistakes a rushed team is likely to make."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import run
from firstdoor import data, region, store

ROOT = Path(__file__).resolve().parents[1]


def quietly(*args):
    log = io.StringIO()
    with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        code = run.main([*args])
    return code, log.getvalue()


class CommandTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def empty(self, **hospital):
        folder = self.tmp / "data"
        data.write_rows(folder / "hospitals.csv", data.HOSPITAL_COLUMNS,
                        [hospital] if hospital else [])
        data.write_rows(folder / "stands.csv", data.STAND_COLUMNS, [])
        return folder

    def test_all_on_the_sample_writes_every_output_marked_synthetic(self):
        out = self.tmp / "out"
        code, log = quietly("all", "--no-pdf", "--data", str(ROOT / "data" / "sample"),
                            "--out", str(out))
        self.assertEqual(code, 0, log)
        for name in ("cards/S01.html", "survey.html", "map.svg", "map.html", "map.md",
                     "tables.html", "sensitivity.md", "results.md", "validation.md"):
            self.assertIn("SYNTHETIC", (out / name).read_text(encoding="utf-8"), name)

    def test_with_no_data_reports_say_not_tested(self):
        out = self.tmp / "out"
        code, log = quietly("all", "--no-pdf", "--data", str(self.empty()), "--out", str(out))
        self.assertEqual(code, 0, log)
        for name in ("results.md", "validation.md"):
            self.assertIn("not tested", (out / name).read_text(encoding="utf-8"), name)

    def test_coordinates_far_from_the_centre_are_queried(self):
        folder = self.empty(id="H01", name="Swapped", lat="77.0", lon="12.0")
        (folder / "config.json").write_text(
            '{"center_lat": "12.0", "center_lon": "77.0", "radius_km": "10"}', encoding="utf-8")
        code, log = quietly("build", "--no-pdf", "--data", str(folder),
                            "--out", str(self.tmp / "out"))
        self.assertEqual(code, 0, log)
        self.assertIn("check lat and lon", log)
        self.assertIn("H01", log)

    def test_excel_style_time_with_seconds(self):
        self.assertEqual(data.period_of("8:05:00 PM"), "night")

    def add_login(self, password):
        with mock.patch("getpass.getpass", return_value=password):
            return quietly("user", "--name", "asha", "--role", "dispatcher",
                           "--state", str(self.tmp))

    def test_a_login_can_be_added_from_the_command_line(self):
        code, log = self.add_login("correct-horse")
        self.assertEqual(code, 0, log)
        self.assertNotIn("correct-horse", log)
        db = store.Store(self.tmp / "roadsos.db")
        self.addCleanup(db.close)
        self.assertEqual(db.user("asha")["role"], "dispatcher")

    def test_a_weak_password_is_a_message(self):
        code, log = self.add_login("short")
        self.assertEqual(code, 1)
        self.assertIn("error: a password needs 8 characters", log)

    def test_a_half_failed_road_download_keeps_the_roads_already_there(self):
        place = {"id": "osm-node-1", "kind": "town", "name": "T", "ta": "", "lat": 11.0,
                 "lon": 78.0, "phone": "", "flags": []}
        old = [[[78.0, 11.0], [78.1, 11.1]], [[79.0, 12.0], [79.1, 12.1]]]
        ring = [[77.0, 10.0], [79.0, 10.0], [79.0, 12.0], [77.0, 10.0]]
        region.save(self.tmp, [place], [ring], old, "2026-12-25")
        labels = [{"label": "NH32", "line": [[78.0, 11.0], [78.1, 11.1]]}]
        region.save_layer(self.tmp, "named_roads", labels, "2026-12-25")

        def fake(name):
            if name == region.ROAD_QUERIES[1]:
                raise data.DataError("cut off")
            return {"elements": [{"id": 1, "type": "way", "tags": {},
                                  "geometry": [{"lat": 9, "lon": 78}, {"lat": 9.1, "lon": 78}]}]}

        with mock.patch("firstdoor.region.download", fake), mock.patch("time.sleep"):
            code, log = quietly("region", "--only", "roads", "--area", str(self.tmp))
        self.assertEqual(code, 0, log)
        self.assertIn("kept the roads already on disk", log)
        self.assertEqual(region.load(self.tmp).roads, old)
        self.assertEqual(region.load(self.tmp).named_roads, labels)  # labels never shrink

    def test_bad_data_is_a_message_not_a_traceback(self):
        folder = self.empty(id="H01", neuro_day="perhaps")
        code, log = quietly("build", "--data", str(folder), "--out", str(self.tmp / "out"))
        self.assertEqual(code, 1)
        self.assertIn("error: hospitals.csv row H01", log)


if __name__ == "__main__":
    unittest.main()
