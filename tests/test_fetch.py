import tempfile
import unittest
import urllib.parse
from pathlib import Path

from firstdoor import data, fetch
from tests.helpers import config

ANSWER = {"elements": [
    {"type": "node", "id": 1, "lat": 12.001, "lon": 77.0,
     "tags": {"name": "Renamed on the map", "amenity": "hospital"}},
    {"type": "way", "id": 2, "center": {"lat": 12.05, "lon": 77.0},
     "tags": {"name": "Far Hospital", "contact:phone": "+91 80 0000 0000"}},
    {"type": "relation", "id": 3, "center": {"lat": 12.002, "lon": 77.0}, "tags": {}},
]}


class MergeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "hospitals.csv"
        rows = [
            {"id": "osm-node-1", "name": "Checked name", "lat": "12.0010", "lon": "77.0000",
             "neuro_day": "yes", "checked_by": "AB", "checked_on": "2026-12-24"},
            {"id": "H01", "name": "Added by hand", "lat": "12.0", "lon": "77.0"},
        ]
        data.write_rows(self.path, data.HOSPITAL_COLUMNS, rows)
        self.before = self.path.read_bytes()

    def test_adds_new_rows_only_and_leaves_checked_rows_byte_for_byte(self):
        added = fetch.merge(self.path, fetch.parse(ANSWER, config()))
        self.assertEqual([h.id for h in added], ["osm-relation-3", "osm-way-2"])  # nearest first
        self.assertTrue(self.path.read_bytes().startswith(self.before))
        hospitals = {h.id: h for h in data.load_hospitals(self.path)}
        self.assertEqual(len(hospitals), 4)
        self.assertEqual(hospitals["osm-node-1"].name, "Checked name")
        self.assertEqual(hospitals["osm-way-2"].phone, "+91 80 0000 0000")
        self.assertEqual(hospitals["osm-way-2"].capability("emergency", "day"), "unknown")
        self.assertIsNone(hospitals["osm-way-2"].checked_on)
        self.assertIn("osm-relation-3", hospitals["osm-relation-3"].name)

    def test_running_twice_adds_nothing(self):
        fetch.merge(self.path, fetch.parse(ANSWER, config()))
        self.assertEqual(fetch.merge(self.path, fetch.parse(ANSWER, config())), [])

    def test_request_is_generic(self):
        request = fetch.build_request(config(radius_km=8))
        self.assertEqual(request.get_header("User-agent"), "firstdoor-prototype")
        self.assertIn("8000%2C12.0%2C77.0", request.data.decode())

    def test_request_also_asks_for_block_health_centres(self):
        sent = urllib.parse.unquote_plus(fetch.build_request(config()).data.decode())
        self.assertIn('["healthcare"]["name"~', sent)
        self.assertIn("CHC", sent)


class CallListTest(unittest.TestCase):
    def test_nearest_first_but_specialist_places_last(self):
        def place(hid, name, lat):
            return data.Hospital(id=hid, name=name, lat=lat, lon=77.0)

        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "calls.html"
            fetch.write_call_list(target, [place("a", "Netra Eye Hospital", 12.001),
                                           place("b", "CHC, Far Village", 12.05),
                                           place("c", "Near Hospital", 12.01)], config())
            page = target.read_text(encoding="utf-8")
        order = sorted(("Netra Eye", "CHC, Far", "Near Hospital"), key=page.index)
        self.assertEqual(order, ["Near Hospital", "CHC, Far", "Netra Eye"])
        self.assertIn("phone last", page)


if __name__ == "__main__":
    unittest.main()
