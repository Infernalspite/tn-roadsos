"""Tracker and crash rule on drawn-by-hand movements. No camera, model or install needed."""
import unittest

from firstdoor.detect.crash import CrashRule
from firstdoor.detect.track import Detection, Tracker

FPS = 10


def det(kind, cx, cy, w, h, score=0.9):
    return Detection(kind, (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), score)


def car(cx, cy=300):
    return det("vehicle", cx, cy, 160, 100)


def bike(cx, cy=300):
    return det("two_wheeler", cx, cy, 70, 80)


def standing(cx, cy=300):
    return det("person", cx, cy, 40, 120)


def lying(cx, cy=330):
    return det("person", cx, cy, 120, 40)


def run(scene, seconds, fps=FPS):
    """scene(t) -> detections. Returns every alert the rule raises."""
    tracker, rule, alerts = Tracker(), CrashRule(), []
    for n in range(int(seconds * fps)):
        t = n / fps
        tracks = tracker.update(scene(t), t)
        alerts += rule.check(tracks, t)
    return alerts


def drive(start, speed, stop_at):
    """x position of something moving at `speed` px/s that halts dead at time stop_at."""
    return lambda t: start + speed * min(t, stop_at)


def brake(start, speed, begin, over):
    """Moves at `speed`, then slows evenly to a halt over `over` seconds."""
    def x(t):
        if t <= begin:
            return start + speed * t
        u = min(t - begin, over)
        return start + speed * begin + speed * u - speed * u * u / (2 * over)
    return x


class Tracking(unittest.TestCase):
    def test_a_moving_thing_keeps_its_number(self):
        tracker = Tracker()
        ids = set()
        for n in range(30):
            ids.update(t.id for t in tracker.update([car(100 + 25 * n)], n / FPS))
        self.assertEqual(len(ids), 1)

    def test_a_faint_sighting_keeps_it_alive_but_never_starts_one(self):
        tracker = Tracker()
        self.assertEqual(tracker.update([det("vehicle", 500, 300, 160, 100, score=0.2)], 0), [])
        first = tracker.update([car(100)], 0.1)[0].id
        for n in range(2, 8):
            tracks = tracker.update([det("vehicle", 100, 300, 160, 100, score=0.2)], n / FPS)
            self.assertEqual([t.id for t in tracks], [first])

    def test_a_fast_two_wheeler_stays_one_track_at_five_frames_a_second(self):
        tracker = Tracker()
        ids = set()
        for n in range(12):
            ids.update(t.id for t in tracker.update([bike(100 + 60 * n)], n / 5))
        self.assertEqual(len(ids), 1)

    def test_a_person_never_takes_over_a_vehicles_track(self):
        tracker = Tracker()
        first = tracker.update([car(100)], 0)[0].id
        tracks = tracker.update([det("person", 100, 300, 160, 100)], 0.1)
        self.assertNotIn(first, [t.id for t in tracks if t.kind == "person"])

    def test_something_gone_for_two_seconds_is_forgotten(self):
        tracker = Tracker()
        tracker.update([car(100)], 0)
        tracker.update([], 2.5)
        self.assertEqual(tracker.tracks, [])


class Crash(unittest.TestCase):
    def test_a_bike_hitting_a_car_raises_one_alert(self):
        bike_x, car_x = drive(100, 200, 2.0), drive(800, -130, 2.0)  # meet at 500 and 540
        alerts = run(lambda t: [bike(bike_x(t)), car(car_x(t))], 10)
        self.assertEqual(len(alerts), 1)
        alert = alerts[0]
        self.assertEqual((alert["vehicles"], alert["two_wheeler"]), (2, True))
        self.assertAlmostEqual(alert["impact"], 2.0, delta=0.8)
        self.assertGreaterEqual(alert["raised"] - alert["impact"], 3.0)

    def test_a_fallen_rider_beside_a_two_wheeler(self):
        bike_x = drive(100, 220, 2.0)

        def scene(t):
            person = lying(bike_x(t) + 80) if t >= 2.0 else standing(bike_x(t), 270)
            return [bike(bike_x(t)), person]

        alerts = run(scene, 10)
        self.assertEqual(len(alerts), 1)
        self.assertTrue(alerts[0]["person_down"])
        self.assertTrue(alerts[0]["two_wheeler"])

    def test_queueing_at_a_red_light_is_not_a_crash(self):
        first, second = brake(300, 200, 1.0, 3.0), brake(0, 200, 1.6, 3.0)
        self.assertEqual(run(lambda t: [car(first(t)), car(second(t))], 12), [])

    def test_hard_braking_with_nothing_around_is_not_a_crash(self):
        x = drive(100, 300, 1.5)
        self.assertEqual(run(lambda t: [car(x(t))], 10), [])

    def test_parked_vehicles_touching_are_not_a_crash(self):
        self.assertEqual(run(lambda t: [car(300), bike(400)], 10), [])

    def test_passing_each_other_is_not_a_crash(self):
        left, right = drive(0, 200, 99), drive(900, -200, 99)
        self.assertEqual(run(lambda t: [car(left(t)), car(right(t))], 6), [])

    def test_moving_off_again_is_not_a_crash(self):
        def bike_x(t):
            return 100 + 200 * min(t, 2.0) + 200 * max(0, t - 3.0)

        self.assertEqual(run(lambda t: [bike(bike_x(t)), car(580)], 8), [])

    def test_someone_lying_by_a_bike_that_never_moved_is_not_a_crash(self):
        self.assertEqual(run(lambda t: [bike(400), lying(470)], 10), [])

    def test_a_walker_stopping_by_a_parked_bike_is_not_a_crash(self):
        x = drive(100, 150, 2.0)
        self.assertEqual(run(lambda t: [standing(x(t)), bike(460)], 10), [])


class FiveFramesASecond(unittest.TestCase):
    """The rate the control room can keep up with on a laptop without a graphics card."""

    def test_a_bike_hitting_a_car_is_still_caught(self):
        bike_x, car_x = drive(100, 200, 2.0), drive(800, -130, 2.0)
        alerts = run(lambda t: [bike(bike_x(t)), car(car_x(t))], 10, fps=5)
        self.assertEqual([a["vehicles"] for a in alerts], [2])

    def test_a_fast_bike_hitting_a_parked_car_is_caught(self):
        bike_x = drive(0, 320, 2.0)
        alerts = run(lambda t: [bike(bike_x(t)), car(720)], 10, fps=5)
        self.assertEqual(len(alerts), 1)

    def test_queueing_is_still_not_a_crash(self):
        first, second = brake(300, 200, 1.0, 3.0), brake(0, 200, 1.6, 3.0)
        self.assertEqual(run(lambda t: [car(first(t)), car(second(t))], 12, fps=5), [])


if __name__ == "__main__":
    unittest.main()
