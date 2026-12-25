"""The incident flow: where, what, which, ambulance, tell, log."""
import csv
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from firstdoor import incidents
from firstdoor.data import Ambulance, Site
from tests.helpers import AS_OF, config, toy_hospitals, toy_table


class Clock:
    """A clock the test moves by hand. Starts at 10:00, a day-time hour."""

    def __init__(self, hour=10):
        self.now = datetime(AS_OF.year, AS_OF.month, AS_OF.day, hour).timestamp()

    def __call__(self):
        return self.now

    def tick(self, seconds):
        self.now += seconds


def build(state=None, clock=None, hospitals=None):
    table = toy_table()
    table.set("A1", "S", 4, 1.6, "osrm")
    table.set("A2", "S", 9, 3.6, "osrm")
    return incidents.Control(
        hospitals=hospitals or toy_hospitals(), table=table, cfg=config(),
        sites=[Site("S", "Station Road", 12.0, 77.0)],
        ambulances=[Ambulance("A2", "Ambulance 2", 12.0, 77.0),
                    Ambulance("A1", "Ambulance 1", 12.0, 77.0)],
        state=state, clock=clock or Clock())


HEAD = {"breathing": "no", "head": "yes", "bone": "no"}


class Questions(unittest.TestCase):
    def test_breathing_or_bleeding_wins_over_everything(self):
        answers = {"breathing": "yes", "head": "yes", "bone": "yes"}
        self.assertEqual(incidents.category_of(answers), "airway_bleeding")

    def test_head_then_bone(self):
        self.assertEqual(incidents.category_of(HEAD), "head")
        self.assertEqual(incidents.category_of({"breathing": "no", "head": "no", "bone": "yes"}),
                         "fracture")

    def test_doubt_about_something_more_urgent_means_not_sure(self):
        self.assertEqual(incidents.category_of({"breathing": "unsure", "head": "yes"}), "unsure")
        self.assertEqual(incidents.category_of({"breathing": "no", "head": "unsure",
                                                "bone": "yes"}), "unsure")

    def test_no_answer_means_not_sure(self):
        self.assertEqual(incidents.category_of({}), "unsure")
        self.assertEqual(incidents.category_of({"breathing": "no", "head": "no", "bone": "no"}),
                         "unsure")


class Alerts(unittest.TestCase):
    def test_a_camera_alert_waits_for_a_person(self):
        control = build()
        incident = control.report("camera", "S", detail={"vehicles": 2})
        self.assertEqual(incident["status"], "alert")
        self.assertIsNone(incident["ambulance"])
        self.assertIsNone(incident["asking"])

    def test_confirming_sends_the_nearest_free_ambulance(self):
        control = build()
        first = control.report("camera", "S")
        second = control.report("camera", "S")
        self.assertEqual(control.confirm(first["id"])["ambulance"]["id"], "A1")
        self.assertEqual(control.confirm(second["id"])["ambulance"]["id"], "A2")

    def test_when_no_ambulance_is_free_the_incident_says_so(self):
        control = build()
        for _ in range(2):
            control.report("bystander", "S")
        third = control.report("bystander", "S")
        self.assertIsNone(third["ambulance"])
        self.assertIn("no free ambulance", third["events"][-1]["note"])

    def test_a_bystander_report_needs_no_second_confirmation(self):
        incident = build().report("bystander", "S")
        self.assertEqual(incident["status"], "confirmed")
        self.assertEqual(incident["ambulance"]["id"], "A1")

    def test_a_rejected_alert_is_closed_and_sends_nothing(self):
        control = build()
        incident = control.report("camera", "S")
        self.assertEqual(control.reject(incident["id"])["status"], "rejected")
        with self.assertRaises(incidents.IncidentError):
            control.confirm(incident["id"])

    def test_unknown_source_place_and_incident_are_refused(self):
        control = build()
        for bad in (lambda: control.report("rumour", "S"),
                    lambda: control.report("camera", "nowhere"),
                    lambda: control.confirm("I999")):
            with self.assertRaises(incidents.IncidentError):
                bad()


class Choosing(unittest.TestCase):
    def setUp(self):
        self.control = build()
        self.iid = self.control.report("bystander", "S")["id"]

    def test_head_injury_asks_the_capable_hospital_and_says_why(self):
        incident = self.control.answer(self.iid, HEAD)
        self.assertEqual(incident["status"], "asking")
        self.assertEqual(incident["asking"]["id"], "mid")
        self.assertEqual(incident["nearest"]["id"], "near")
        self.assertIn("neurosurgeon", incident["reason"])
        self.assertIn("11 min farther", incident["reason"])

    def test_cannot_take_moves_to_the_next_door_at_once(self):
        self.control.answer(self.iid, HEAD)
        incident = self.control.reply(self.iid, "mid", accept=False, why="ct")
        # "far" is 27 min farther than the nearest emergency, over the 15-min limit
        self.assertEqual(incident["asking"]["id"], "near")
        self.assertEqual(incident["then"]["id"], "far")
        self.assertEqual(incident["refused"], [{"id": "mid", "why": "CT not working"}])

    def test_the_refusal_is_recorded_in_the_capability_table(self):
        self.control.answer(self.iid, HEAD)
        self.control.reply(self.iid, "mid", accept=False, why="ct")
        mid = {h.id: h for h in self.control.current_hospitals()}["mid"]
        self.assertEqual(mid.capability("ct", "day"), "no")
        self.assertEqual(mid.capability("ct", "night"), "no")
        self.assertEqual(mid.capability("neuro", "day"), "yes")
        other = self.control.report("bystander", "S")["id"]
        self.assertNotEqual(self.control.answer(other, HEAD)["asking"]["id"], "mid")

    def test_a_refusing_hospital_is_never_asked_again_for_that_victim(self):
        self.control.answer(self.iid, {"breathing": "yes"})
        incident = self.control.reply(self.iid, "near", accept=False, why="ct")
        self.assertNotEqual(incident["asking"]["id"], "near")

    def test_when_every_door_refuses_the_screen_says_call_112(self):
        self.control.answer(self.iid, {"breathing": "yes"})
        incident = self.control.view(self.iid)
        while incident["status"] == "asking":
            incident = self.control.reply(self.iid, incident["asking"]["id"], accept=False,
                                          why="emergency")
        self.assertEqual(incident["status"], "no_hospital")
        self.assertIn("112", incident["reason"])

    def test_only_the_hospital_being_asked_can_reply(self):
        self.control.answer(self.iid, HEAD)
        with self.assertRaises(incidents.IncidentError):
            self.control.reply(self.iid, "far", accept=True)

    def test_a_refusal_needs_a_reason_from_the_list(self):
        self.control.answer(self.iid, HEAD)
        with self.assertRaises(incidents.IncidentError):
            self.control.reply(self.iid, "mid", accept=False, why="busy lunch")

    def test_accept_then_arrive_frees_the_ambulance(self):
        self.control.answer(self.iid, HEAD)
        self.assertEqual(self.control.reply(self.iid, "mid", accept=True)["status"], "accepted")
        self.assertEqual(self.control.arrived(self.iid)["status"], "arrived")
        self.assertEqual(self.control.report("bystander", "S")["ambulance"]["id"], "A1")

    def test_answers_can_be_corrected_until_the_hospital_accepts(self):
        self.control.answer(self.iid, {})
        self.assertEqual(self.control.answer(self.iid, HEAD)["asking"]["id"], "mid")
        self.control.reply(self.iid, "mid", accept=True)
        with self.assertRaises(incidents.IncidentError):
            self.control.answer(self.iid, {})

    def test_night_uses_the_night_answers(self):
        control = build(clock=Clock(hour=23))
        iid = control.report("bystander", "S")["id"]
        incident = control.answer(iid, HEAD)
        self.assertEqual(incident["period"], "night")
        self.assertEqual(incident["asking"]["id"], "near")  # "mid" has no neurosurgeon at night


class Log(unittest.TestCase):
    def test_every_delay_is_timed_from_the_first_report(self):
        clock = Clock()
        control = build(clock=clock)
        iid = control.report("camera", "S")["id"]
        clock.tick(20)
        control.confirm(iid)
        clock.tick(30)
        incident = control.answer(iid, HEAD)
        marks = [(e["what"], e["since_start"], e["step"]) for e in incident["events"]]
        self.assertEqual(marks[0], ("reported", 0, 0))
        self.assertEqual(marks[1], ("confirmed", 20, 20))
        self.assertEqual(marks[-1][1:], (50, 0))

    def test_timeline_csv_has_a_line_per_event(self):
        control = build()
        control.report("bystander", "S")
        lines = control.timeline_csv().strip().splitlines()
        self.assertEqual(lines[0], "incident_id,source,place,event,since_start_s,step_s,note")
        self.assertEqual(len(lines), 1 + len(control.view("I001")["events"]))

    def test_a_name_cannot_become_a_spreadsheet_formula(self):
        hospitals = toy_hospitals()
        hospitals[0].name = '=HYPERLINK("http://evil.example")'
        control = build(hospitals=hospitals)
        iid = control.report("bystander", "S")["id"]
        control.answer(iid, {"breathing": "yes"})
        rows = list(csv.reader(control.timeline_csv().splitlines()))
        self.assertTrue(rows[-1][-1].startswith("'="), rows[-1][-1])

    def test_incidents_saved_from_another_area_are_left_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = build(state=tmp)
            keep = first.report("bystander", "S")["id"]
            other = first.report("bystander", "S")["id"]
            first.answer(other, HEAD)  # asks "mid"
            again = build(state=tmp, hospitals=[h for h in toy_hospitals() if h.id != "mid"])
            self.assertEqual([i["id"] for i in again.all()], [keep])
            self.assertEqual(again.report("bystander", "S")["id"], "I003")

    def test_state_survives_a_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = build(state=tmp)
            iid = first.report("bystander", "S")["id"]
            first.answer(iid, HEAD)
            first.reply(iid, "mid", accept=False, why="neuro")
            again = build(state=tmp)
            self.assertEqual(again.view(iid)["asking"]["id"], "near")
            mid = {h.id: h for h in again.current_hospitals()}["mid"]
            self.assertEqual(mid.capability("neuro", "day"), "no")
            self.assertEqual(again.report("bystander", "S")["id"], "I002")
            self.assertTrue((Path(tmp) / "updates.csv").exists())


class Updates(unittest.TestCase):
    def test_a_later_phone_check_replaces_a_refusal(self):
        hospitals = toy_hospitals()
        update = {"hospital_id": "mid", "capability": "neuro", "period": "day",
                  "date": (AS_OF - timedelta(days=5)).isoformat()}
        after = incidents.apply_updates(hospitals, [update])  # checked yesterday
        self.assertEqual(after[1].capability("neuro", "day"), "yes")

    def test_a_refusal_after_the_last_check_counts_as_no(self):
        hospitals = toy_hospitals()
        update = {"hospital_id": "mid", "capability": "neuro", "period": "day",
                  "date": AS_OF.isoformat()}
        after = incidents.apply_updates(hospitals, [update])
        self.assertEqual(after[1].capability("neuro", "day"), "no")
        self.assertEqual(hospitals[1].capability("neuro", "day"), "yes")  # original untouched

    def test_restore_removes_a_hospitals_refusals(self):
        control = build()
        iid = control.report("bystander", "S")["id"]
        control.answer(iid, HEAD)
        control.reply(iid, "mid", accept=False, why="ct")
        control.restore("mid")
        mid = {h.id: h for h in control.current_hospitals()}["mid"]
        self.assertEqual(mid.capability("ct", "day"), "yes")


if __name__ == "__main__":
    unittest.main()
