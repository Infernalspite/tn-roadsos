"""Anonymised outputs, checked on a copy of the sample dressed up as real data."""
import contextlib
import io
import re
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path

import run
from firstdoor import data, public, score, travel
from tests.helpers import hospital

ROOT = Path(__file__).resolve().parents[1]
PHONE = "+91 98765 43210"


def make_real_like(folder):
    """Sample data with names that would be a leak if they reached a public file."""
    shutil.copytree(ROOT / "data" / "sample", folder)
    for path in folder.glob("*.csv"):
        text = path.read_text(encoding="utf-8").replace("SYNTHETIC ", "Qzx ")
        path.write_text(text.replace("SYNTHETIC", "x"), encoding="utf-8")
    hospitals = data.load_hospitals(folder / "hospitals.csv")
    hospitals[0].id, hospitals[0].phone = "osm-node-987654", PHONE
    hospitals[1].name = "Qzx District Care"
    data.write_rows(folder / "hospitals.csv", data.HOSPITAL_COLUMNS,
                    [data.hospital_row(h) for h in hospitals])
    survey = (folder / "survey.csv").read_text(encoding="utf-8").replace(",H01,", ",osm-node-987654,")
    survey += "z-001-1,S01,2026-12-25,11:00,baseline,no,B1,head,other,Qzx Hidden Clinic,5,call Ravi\n"
    (folder / "survey.csv").write_text(survey, encoding="utf-8")
    drives = (folder / "drive_times.csv").read_text(encoding="utf-8").replace(",H01,", ",osm-node-987654,")
    (folder / "drive_times.csv").write_text(drives.replace("two-wheeler", "KA01AB1234"),
                                            encoding="utf-8")


def secrets(folder):
    found = ["osm-node-987654", PHONE, "Qzx Hidden Clinic", "call Ravi", "KA01AB1234"]
    for h in data.load_hospitals(folder / "hospitals.csv"):
        found += [h.name, h.landmark]
    return [s for s in found if len(s) > 5]


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.real = self.tmp / "real"
        make_real_like(self.real)

    def run_quietly(self, *args):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(run.main([*args]), 0)

    def assert_clean(self, texts):
        for secret in secrets(self.real):
            for name, text in texts.items():
                self.assertNotIn(secret, text, f"'{secret}' leaked into {name}")


def files(folder):
    return {p.name: p.read_text(encoding="utf-8") for p in folder.rglob("*") if p.is_file()}


class ExportTest(Base):
    def test_export_has_no_names_and_reproduces_the_scores(self):
        self.run_quietly("export-public", "--data", str(self.real), "--to", str(self.tmp / "pub"))
        self.assert_clean(files(self.tmp / "pub"))

        def outcomes(folder):
            ds = data.load_dataset(folder)
            cfg = data.load_config(folder, ROOT)
            table = travel.TravelTable.load(folder / "travel_times.json")
            added = travel.fill_estimates(table, ds.stands, ds.routable, travel.grid_points(cfg))
            rows = score.score_rows(ds.survey, {s.id for s in ds.stands}, ds.hospitals, table, cfg)
            return added, [(s.outcome, s.minutes_lost) for s in rows]

        added, public_scores = outcomes(self.tmp / "pub")
        self.assertEqual(added, 0, "public data must carry every travel time it needs")
        self.assertEqual(public_scores, outcomes(self.real)[1])

    def test_public_build_outputs_contain_no_names(self):
        out = self.tmp / "out"
        self.run_quietly("all", "--public", "--no-pdf", "--data", str(self.real), "--out", str(out))
        made = files(out)
        self.assertIn("map.html", made)
        self.assertIn("Hospital A", made["tables.html"])
        self.assertIn("maxZoom: 13", made["map.html"])
        self.assert_clean(made)


class ZipTest(Base):
    def test_zip_carries_public_data_only(self):
        target = self.tmp / "poc.zip"
        with contextlib.redirect_stdout(io.StringIO()):
            public.make_zip(ROOT, self.real, target)
        with zipfile.ZipFile(target) as z:
            names = z.namelist()
            texts = {n: z.read(n).decode("utf-8", "replace") for n in names
                     if n.startswith(("data_public/", "out/", "data/"))
                     and not n.startswith("data/sample/")}
        for wanted in ("run.py", "data_public/hospitals.csv", "data/hospitals.csv",
                       "data/sample/hospitals.csv", "out/map.svg", "app/control.html",
                       "firstdoor/detect/crash.py", "requirements-detector.txt",
                       "data_public/cameras.csv"):
            self.assertIn(wanted, names)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for linked in re.findall(r"\]\((?!http)([^)#]+)\)", readme):
            self.assertIn(linked, names)  # the README must not point at a missing file
        for name in names:
            self.assertFalse(any(part.startswith(".") for part in name.split("/")), name)  # no hidden files
            self.assertNotIn("StopShort", name)
            self.assertNotIn("__pycache__", name)
            self.assertFalse(name.endswith((".onnx", ".avi", ".mp4")), name)
            self.assertNotEqual(name, "config.json")
        self.assert_clean(texts)

    def test_leak_check_stops_the_zip(self):
        leaky = self.tmp / "leaky"
        leaky.mkdir()
        (leaky / "notes.md").write_text("Call Qzx District Care", encoding="utf-8")
        with self.assertRaisesRegex(data.DataError, "notes.md"):
            public.check_leaks(leaky, data.load_hospitals(self.real / "hospitals.csv"))

    def test_a_common_landmark_in_the_docs_does_not_block_but_in_public_data_does(self):
        hospitals = [hospital("H01", name="Qzx Care Hospital")]
        hospitals[0].landmark = "near bus stand"
        folder = self.tmp / "stage"
        (folder / "docs").mkdir(parents=True)
        (folder / "docs" / "a.md").write_text("the card says near bus stand", encoding="utf-8")
        public.check_leaks(folder, hospitals)
        (folder / "out").mkdir()
        (folder / "out" / "b.md").write_text("near bus stand", encoding="utf-8")
        with self.assertRaisesRegex(data.DataError, "out/b.md"):
            public.check_leaks(folder, hospitals)


if __name__ == "__main__":
    unittest.main()
