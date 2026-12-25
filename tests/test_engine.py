import unittest

from firstdoor import engine
from tests.helpers import config, hospital, toy_hospitals, toy_table


class RecommendTest(unittest.TestCase):
    def setUp(self):
        self.hospitals = toy_hospitals()
        self.table = toy_table()

    def rec(self, category, period="day", **cfg):
        return engine.recommend("S", category, period, self.hospitals, self.table, config(**cfg))

    def test_breathing_goes_to_nearest_checked_emergency(self):
        r = self.rec("airway_bleeding")
        self.assertEqual(r.primary.id, "near")  # stale (3 min) and unknown (4 min) excluded
        self.assertEqual(r.primary.minutes, 8)
        self.assertEqual(r.backup.id, "mid")

    def test_unsure_goes_to_nearest(self):
        self.assertEqual(self.rec("unsure").primary.id, "near")

    def test_head_day_goes_to_capable_within_T(self):
        r = self.rec("head")
        self.assertEqual(r.primary.id, "mid")
        self.assertIsNone(r.next_door)

    def test_head_with_small_T_goes_nearest_and_names_next_door(self):
        r = self.rec("head", T_minutes=10)
        self.assertEqual((r.primary.id, r.next_door.id), ("near", "mid"))

    def test_head_night_neuro_off_at_mid(self):
        r = self.rec("head", "night")
        self.assertEqual((r.primary.id, r.next_door.id), ("near", "far"))

    def test_head_backup_with_no_second_capable_is_next_emergency(self):
        r = self.rec("head", "night", T_minutes=30)  # far is the only capable one at night
        self.assertEqual(r.primary.id, "far")
        self.assertEqual(r.backup.id, "near")

    def test_fracture_goes_to_orthopaedics(self):
        self.assertEqual(self.rec("fracture").primary.id, "mid")

    def test_fracture_without_orthopaedics_goes_to_nearest(self):
        only = [hospital("near", emergency="yes")]
        r = engine.recommend("S", "fracture", "day", only, self.table, config())
        self.assertEqual(r.primary.id, "near")
        self.assertIsNone(r.backup)

    def test_no_emergency_gives_no_hospital(self):
        only = [hospital("unknown", emergency="unknown")]
        r = engine.recommend("S", "head", "day", only, self.table, config())
        self.assertIsNone(r.primary)


class StaleTest(unittest.TestCase):
    def test_exactly_stale_days_old_still_counts(self):
        self.assertFalse(engine.is_stale(hospital("a", checked_days_ago=30), config()))

    def test_older_than_stale_days_drops_off(self):
        self.assertTrue(engine.is_stale(hospital("a", checked_days_ago=31), config()))

    def test_never_checked_is_stale(self):
        self.assertTrue(engine.is_stale(hospital("a", checked_days_ago=None), config()))


class AcceptableTest(unittest.TestCase):
    def setUp(self):
        self.hospitals = toy_hospitals()
        self.table = toy_table()

    def ok(self, category, period="day", **cfg):
        return engine.acceptable("S", category, period, self.hospitals, self.table, config(**cfg))

    def test_airway_within_tolerance_of_nearest(self):
        self.assertEqual(self.ok("airway_bleeding"), {"near"})
        self.assertEqual(self.ok("airway_bleeding", nearest_tolerance_minutes=11), {"near", "mid"})

    def test_head_capable_primary_accepts_capable_within_T(self):
        self.assertEqual(self.ok("head"), {"mid"})

    def test_head_nearest_primary_accepts_nearest(self):
        self.assertEqual(self.ok("head", "night"), {"near"})

    def test_fracture_within_tolerance_of_best(self):
        self.assertEqual(self.ok("fracture"), {"mid"})

    def test_capability_only_ignores_distance(self):
        right = engine.right_capability("head", "day", self.hospitals, config())
        self.assertEqual(right, {"mid", "far"})

    def test_minutes_lost(self):
        lost = engine.minutes_lost("S", "near", "head", "day", self.hospitals, self.table, config())
        self.assertEqual(lost, 3)  # 8 + 14 - 19

    def test_no_minutes_lost_when_named_hospital_is_capable(self):
        lost = engine.minutes_lost("S", "far", "head", "day", self.hospitals, self.table, config())
        self.assertIsNone(lost)


if __name__ == "__main__":
    unittest.main()
