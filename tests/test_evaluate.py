"""Scoring the detector."""
import tempfile
import unittest
from pathlib import Path

from firstdoor import data, evaluate


def clip(name, crash_at="", split="report"):
    return {"file": name, "crash_at": crash_at, "split": split}


def result(duration, *alerts):
    return {"duration": duration,
            "alerts": [{"impact": impact, "raised": raised} for impact, raised in alerts]}


class Detector(unittest.TestCase):
    def test_caught_missed_delay_and_false_alarms(self):
        rows = [clip("a.mp4", "4"), clip("b.mp4", "10"), clip("day.mp4")]
        results = {"a.mp4": result(20, (4.2, 7.5)), "b.mp4": result(30),
                   "day.mp4": result(1800, (100, 104), (900, 904))}
        s = evaluate.score(rows, results)["report"]
        self.assertEqual((s["crashes"], s["caught"], s["missed"]), (2, 1, ["b.mp4"]))
        self.assertEqual(s["delays"], [3.5])
        self.assertEqual(s["false_alarms"], 2)
        self.assertAlmostEqual(s["quiet_hours"], 0.5)

    def test_an_alert_far_from_the_crash_is_a_false_alarm(self):
        s = evaluate.score([clip("a.mp4", "30")], {"a.mp4": result(60, (5, 8))})["report"]
        self.assertEqual((s["caught"], s["false_alarms"]), (0, 1))

    def test_tuning_clips_are_reported_apart(self):
        rows = [clip("a.mp4", "4", "tune"), clip("b.mp4", "4")]
        results = {"a.mp4": result(20, (4, 7)), "b.mp4": result(20)}
        scores = evaluate.score(rows, results)
        self.assertEqual((scores["tune"]["caught"], scores["report"]["caught"]), (1, 0))

    def test_the_report_says_not_tested_when_there_is_nothing(self):
        text = evaluate.detector_report({})
        self.assertIn("not tested", text)

    def test_the_report_gives_counts_not_just_rates(self):
        rows = [clip("a.mp4", "4"), clip("day.mp4")]
        results = {"a.mp4": result(20, (4.2, 7.5)), "day.mp4": result(360)}
        text = evaluate.detector_report(evaluate.score(rows, results))
        self.assertIn("1 of 1", text)
        self.assertIn("5 frames a second", evaluate.detector_report(
            evaluate.score(rows, results), fps=5))
        self.assertIn("0 in 6.0 min", text)

    def test_the_clip_list_is_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            listing = Path(tmp) / "clips.csv"
            listing.write_text("file,crash_at,split\nmissing.mp4,,report\n", encoding="utf-8")
            with self.assertRaisesRegex(data.DataError, "missing.mp4"):
                evaluate.load_clips(listing)
            (Path(tmp) / "x.mp4").write_bytes(b"")
            listing.write_text("file,crash_at,split\nx.mp4,soon,report\n", encoding="utf-8")
            with self.assertRaisesRegex(data.DataError, "soon"):
                evaluate.load_clips(listing)
            listing.write_text("file,crash_at,split\nx.mp4,,practice\n", encoding="utf-8")
            with self.assertRaisesRegex(data.DataError, "practice"):
                evaluate.load_clips(listing)


if __name__ == "__main__":
    unittest.main()
