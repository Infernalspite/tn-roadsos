import tempfile
import unittest
from datetime import date
from pathlib import Path

from firstdoor import data

HEADER = ",".join(data.HOSPITAL_COLUMNS)


def write(folder, text, encoding="utf-8"):
    path = Path(folder) / "hospitals.csv"
    path.write_text(text, encoding=encoding)
    return path


def row(**values):
    return ",".join(values.get(c, "") for c in data.HOSPITAL_COLUMNS)


class LoadHospitalsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def load(self, *rows, encoding="utf-8"):
        return data.load_hospitals(write(self.tmp.name, "\n".join([HEADER, *rows]) + "\n", encoding))

    def test_empty_capability_means_unknown(self):
        (h,) = self.load(row(id="H01", name="A", lat="1", lon="2"))
        self.assertEqual(h.capability("neuro", "night"), "unknown")
        self.assertIsNone(h.checked_on)

    def test_capability_is_case_and_space_insensitive(self):
        (h,) = self.load(row(id="H01", ct_day=" Yes "))
        self.assertEqual(h.capability("ct", "day"), "yes")

    def test_bad_capability_value_names_the_row_and_column(self):
        with self.assertRaisesRegex(data.DataError, "H01.*ct_day"):
            self.load(row(id="H01", ct_day="maybe"))

    def test_day_first_date_is_accepted(self):
        (h,) = self.load(row(id="H01", checked_on="24-12-2026"))
        self.assertEqual(h.checked_on, date(2026, 12, 24))

    def test_unreadable_date_is_an_error_not_a_silent_drop(self):
        with self.assertRaisesRegex(data.DataError, "H01.*checked_on"):
            self.load(row(id="H01", checked_on="yesterday"))

    def test_duplicate_id_is_an_error(self):
        with self.assertRaisesRegex(data.DataError, "H01"):
            self.load(row(id="H01"), row(id="H01"))

    def test_excel_byte_order_mark_and_ansi_files_load(self):
        for encoding in ("utf-8-sig", "cp1252"):
            (h,) = self.load(row(id="H01", name="Café Hospital"), encoding=encoding)
            self.assertEqual((h.id, h.name), ("H01", "Café Hospital"))


class PeriodTest(unittest.TestCase):
    def test_day_is_eight_to_twenty(self):
        got = [data.period_of(t) for t in ("07:59", "08:00", "19:59", "20:00", "7:30 PM")]
        self.assertEqual(got, ["night", "day", "day", "night", "day"])


class ConfigTest(unittest.TestCase):
    def test_data_folder_config_wins_and_as_of_can_be_overridden(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "config.json").write_text('{"city": "Root", "as_of": "2026-12-25"}')
            (root / "data" / "config.json").write_text('{"city": "Local", "as_of": "2026-12-25"}')
            cfg = data.load_config(root / "data", root, as_of="2027-02-01")
            self.assertEqual((cfg.city, cfg.as_of), ("Local", date(2027, 2, 1)))
            self.assertEqual(cfg.T_minutes, 15)


if __name__ == "__main__":
    unittest.main()
