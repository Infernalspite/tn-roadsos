"""What the camera screen counts from the tracker. No detector libraries needed."""
import unittest

from firstdoor.detect.stats import Stats
from firstdoor.detect.track import Track


def thing(number, kind, x, y, size=10):
    return Track(number, kind, (x - size / 2, y - size / 2, x + size / 2, y + size / 2), 0.9, 0)


class Counting(unittest.TestCase):
    def watch(self, stats, tracks, t, speed_of=lambda number: 0.0):
        stats.update(tracks, t, 100, 100, speed_of)

    def test_what_is_in_view_and_how_many_were_followed(self):
        stats = Stats()
        self.watch(stats, [thing(1, "person", 10, 10), thing(2, "vehicle", 90, 50)], 0.0)
        self.watch(stats, [thing(2, "vehicle", 92, 50)], 0.2)
        found = stats.snapshot()
        self.assertEqual(found["now"], {"person": 0, "two_wheeler": 0, "vehicle": 1})
        self.assertEqual(found["total"], {"person": 1, "two_wheeler": 0, "vehicle": 1})
        self.assertEqual(found["most_at_once"], 2)

    def test_the_heat_map_and_zones_follow_where_things_were(self):
        stats = Stats()
        self.watch(stats, [thing(1, "vehicle", 99, 99)], 0.0)
        found = stats.snapshot()
        self.assertEqual((found["heat"][-1][-1], sum(map(sum, found["heat"]))), (1, 1))
        self.assertEqual((found["zones"][-1], sum(found["zones"])), (1, 1))

    def test_standing_still_is_timed_only_once_speed_is_known(self):
        stats = Stats()
        for step in range(11):  # 0.0 to 2.0 s
            self.watch(stats, [thing(1, "vehicle", 50, 50)], step / 5)
        number, kind, seconds = stats.snapshot()["stopped"][0]
        self.assertEqual((number, kind), (1, "vehicle"))
        self.assertAlmostEqual(seconds, 1.6, places=1)  # the first 0.4 s have no speed yet
        self.assertEqual(stats.snapshot()["stood"], 0)  # not yet 3 s

    def test_speed_is_averaged_for_each_video_second(self):
        stats, speeds = Stats(), {1: 2.0, 2: 1.0, 3: 0.5}
        for t in (0.0, 0.6, 1.2):
            self.watch(stats, [thing(1, "vehicle", 10, 10), thing(2, "two_wheeler", 50, 50),
                               thing(3, "person", 80, 80)], t, speeds.get)
        self.assertEqual(stats.snapshot()["speed"], [[0, 1.5, 0.5], [1, 1.5, 0.5]])

    def test_an_empty_camera_reports_nothing_rather_than_zero_speed(self):
        found = Stats().snapshot()
        self.assertEqual((found["speed"], found["stopped"], found["most_at_once"]), ([], [], 0))


if __name__ == "__main__":
    unittest.main()
