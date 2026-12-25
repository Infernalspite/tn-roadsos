import unittest

from firstdoor import data, score, validate
from tests.helpers import config, hospital, toy_hospitals, toy_table


def answer(named, category="head", phase="baseline", time="11:00", rid="d-001-1", **more):
    row = dict(response_id=rid, stand_id="S", date="2026-12-25", time=time, phase=phase,
               had_card_before="no", scenario_id="", category=category,
               named_hospital_id=named, other_name="", seconds="6", notes="")
    row.update(more)
    return row


def hospitals():
    never = hospital("never", checked_days_ago=None, name="Never Checked Hospital")
    named = toy_hospitals() + [never]
    for h in named:
        h.name = h.name if " " in h.name else f"The {h.id} place"
    return named


def table():
    t = toy_table()
    for hid in ("mid", "far", "stale", "unknown"):
        if not t.has("near", hid):
            t.set("near", hid, 10, 4, "osrm")
    t.set("S", "never", 9, 3, "osrm")
    return t


def scored(rows, **cfg):
    return score.score_rows(rows, {"S"}, hospitals(), table(), config(**cfg))


def report(rows):
    return score.report(rows, {"S": "Stand"}, hospitals(), table(), config(), synthetic=False)


class ScoreTest(unittest.TestCase):
    def test_outcomes(self):
        got = [s.outcome for s in scored([
            answer("mid"), answer("near"), answer("mid", "airway_bleeding"),
            answer("dont_know"), answer("never"), answer("other"), answer("near", time="21:00"),
        ])]
        self.assertEqual(got, ["right", "wrong", "wrong", "wrong",
                               "unverified", "unverified", "right"])

    def test_minutes_lost_only_when_the_named_hospital_cannot_treat_it(self):
        lost = [s.minutes_lost for s in scored([answer("near"), answer("far"), answer("mid")])]
        self.assertEqual(lost, [3, None, None])

    def test_capability_only_ignores_distance(self):
        (far,) = scored([answer("far")])
        self.assertEqual((far.outcome, far.capable), ("wrong", True))

    def test_category_falls_back_to_the_scenario(self):
        (s,) = scored([answer("mid", category="", scenario_id="B1")])
        self.assertEqual(s.category, "head")

    def test_unknown_phase_names_the_answer(self):
        with self.assertRaisesRegex(data.DataError, "d-001-1.*phase"):
            scored([answer("mid", phase="later")])


class ReportTest(unittest.TestCase):
    def test_counts_beside_percentages_and_unverified_left_out(self):
        text = report([answer("mid"), answer("near", rid="d-001-2"),
                       answer("never", rid="d-002-1")])
        self.assertIn("1/2 (50%)", text)
        self.assertIn("| baseline | 3 | 2 | 1 | 1/2 (50%)", text)

    def test_untested_things_say_so(self):
        text = report([answer("mid")])
        self.assertIn("| recall | 0 | not tested", text)
        self.assertIn("Night (20:00 to 08:00): not tested", text)

    def test_kill_test_flag(self):
        self.assertIn("KILL TEST", report([answer("mid")]))
        self.assertNotIn("KILL TEST", report([answer("near")]))

    def test_never_names_a_hospital(self):
        text = report([answer("mid"), answer("near"), answer("other", other_name="Secret Clinic")])
        for h in hospitals():
            self.assertNotIn(h.name, text)
        self.assertNotIn("Secret Clinic", text)


class ValidateTest(unittest.TestCase):
    def ride(self, to, actual, weather="dry", start="11:00", setting="urban"):
        return dict(route_id="r", from_id="S", to_id=to, start_time=start,
                    actual_minutes=str(actual), weather=weather, setting=setting)

    def test_errors_and_untested_groups(self):
        text = validate.report([self.ride("near", 10), self.ride("mid", 19)], table(),
                               synthetic=False)
        self.assertIn("| All rides | 2 | 1.0 | 10% |", text)
        self.assertIn("| Rain | 0 | not tested | not tested |", text)
        self.assertIn("| Night | 0 | not tested | not tested |", text)

    def test_no_rides_at_all(self):
        self.assertIn("not tested", validate.report([], table(), synthetic=False))

    def test_unusable_rows_are_counted_not_guessed(self):
        text = validate.report([self.ride("nowhere", 10), self.ride("near", "")], table(),
                               synthetic=False)
        self.assertIn("2 rows could not be used", text)


if __name__ == "__main__":
    unittest.main()
