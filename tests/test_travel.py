import tempfile
import unittest
import urllib.error
from pathlib import Path

from firstdoor import travel
from firstdoor.data import Stand
from tests.helpers import config, hospital


def places():
    stands = [Stand("S01", "Stand", 12.0, 77.0)]
    hospitals = [hospital("H01", lat=12.01, lon=77.0), hospital("H02", lat=12.02, lon=77.0)]
    return stands, hospitals


class EstimateTest(unittest.TestCase):
    def test_straight_line_times_14_over_25_kmh(self):
        minutes, km = travel.estimate((12.0, 77.0), (12.1, 77.0))
        self.assertAlmostEqual(km, 11.12 * 1.4, delta=0.1)
        self.assertAlmostEqual(minutes, km / 25 * 60, places=6)

    def test_grid_stays_inside_the_radius(self):
        grid = travel.grid_points(config(radius_km=1, grid_spacing_m=500))
        self.assertEqual(len(grid), 13)
        self.assertTrue(all(travel.haversine_km(12.0, 77.0, lat, lon) <= 1.01
                            for _, lat, lon in grid))


class TableTest(unittest.TestCase):
    def test_missing_pairs_are_filled_with_marked_estimates(self):
        table = travel.TravelTable()
        travel.fill_estimates(table, *places())
        self.assertEqual(table.source("S01", "H02"), "estimate")
        self.assertEqual(table.source("H01", "H02"), "estimate")
        self.assertEqual(table.minutes("H01", "H01"), 0)

    def test_moving_a_hospital_drops_its_cached_times(self):
        table = travel.TravelTable()
        table.set_point("S01", 12.0, 77.0)
        table.set_point("H01", 12.01, 77.0)
        table.set("S01", "H01", 3, 1, "osrm")
        table.set_point("H01", 12.05, 77.0)
        self.assertFalse(table.has("S01", "H01"))

    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            table = travel.TravelTable()
            table.set_point("S01", 12.0, 77.0)
            table.set("S01", "H01", 3.5, 1.2, "osrm")
            table.save(Path(tmp) / "t.json")
            again = travel.TravelTable.load(Path(tmp) / "t.json")
            self.assertEqual(again.minutes("S01", "H01"), 3.5)
            self.assertEqual(again.source("S01", "H01"), "osrm")


class FetchTest(unittest.TestCase):
    def test_osrm_times_replace_estimates_and_use_lon_lat_order(self):
        stands, hospitals = places()
        table = travel.TravelTable()
        travel.fill_estimates(table, stands, hospitals)
        urls = []

        def fake(url):
            urls.append(url)
            query = dict(p.split("=") for p in url.split("?")[1].split("&"))
            rows = len(query["sources"].split(";"))
            cols = len(query["destinations"].split(";"))
            return {"code": "Ok", "durations": [[600] * cols for _ in range(rows)],
                    "distances": [[4000] * cols for _ in range(rows)]}

        failed = travel.fetch_times(table, stands, hospitals, get=fake, sleep=lambda s: None)
        self.assertEqual(failed, 0)
        self.assertIn("/table/v1/driving/77.000000,12.000000;", urls[0])
        self.assertEqual((table.minutes("S01", "H01"), table.source("S01", "H01")), (10, "osrm"))
        self.assertEqual(table.minutes("H02", "H02"), 0)

    def test_no_request_carries_more_than_100_coordinates(self):
        stands = [Stand(f"S{i}", "s", 12 + i / 1000, 77.0) for i in range(150)]
        hospitals = [hospital(f"H{i}", lat=12.0, lon=77 + i / 1000) for i in range(70)]
        sizes, waits = [], []

        def fake(url):
            sizes.append(len(url.split("/driving/")[1].split("?")[0].split(";")))
            query = dict(p.split("=") for p in url.split("?")[1].split("&"))
            rows = len(query["sources"].split(";"))
            cols = len(query["destinations"].split(";"))
            return {"code": "Ok", "durations": [[60] * cols for _ in range(rows)],
                    "distances": [[100] * cols for _ in range(rows)]}

        table = travel.TravelTable()
        travel.fetch_times(table, stands, hospitals, get=fake, sleep=waits.append)
        self.assertLessEqual(max(sizes), 100)
        self.assertTrue(all(w >= 1 for w in waits))
        self.assertEqual(len(waits), len(sizes) - 1)
        self.assertEqual(table.source("S149", "H69"), "osrm")

    def test_offline_falls_back_to_estimates(self):
        def offline(url):
            raise urllib.error.URLError("no internet")

        table = travel.TravelTable()
        failed = travel.fetch_times(table, *places(), get=offline, sleep=lambda s: None)
        self.assertGreater(failed, 0)
        self.assertEqual(table.source("S01", "H01"), "estimate")


if __name__ == "__main__":
    unittest.main()
