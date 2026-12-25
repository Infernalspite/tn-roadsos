"""Merging, priority, SOS, the backup door, being turned away and coming by auto."""
import unittest
from dataclasses import replace

from firstdoor import area, incidents
from tests.sample_region import PLACES, UNITS, cfg

HERE = (13.000, 80.20)


class Clock:
    def __init__(self):
        self.now = 1_798_200_000.0

    def __call__(self):
        return self.now


def control(units=UNITS, **options):
    return area.AreaControl(PLACES, [], cfg(), units, **options)


def sos(c, at=HERE, **extra):
    return c.report_at("bystander", *at, choose_now=True, **extra)


class Merging(unittest.TestCase):
    def test_two_people_reporting_one_crash_make_one_incident(self):
        clock = Clock()
        c = control(clock=clock)
        first = sos(c, report={"injured": 1})
        clock.now += 120
        second = sos(c, at=(13.001, 80.20), report={"injured": 3, "note": "bus"})
        self.assertEqual(second["id"], first["id"])
        self.assertTrue(second["merged"])
        self.assertEqual(len(c.all()), 1)
        self.assertEqual(len(c.all()[0]["reports"]), 2)
        self.assertEqual(c.all()[0]["priority"], "high")  # three hurt

    def test_far_apart_or_much_later_is_another_crash(self):
        clock = Clock()
        c = control(clock=clock)
        sos(c)
        sos(c, at=(13.01, 80.20))
        clock.now += 16 * 60
        sos(c)
        self.assertEqual(len(c.all()), 3)

    def test_a_person_at_the_spot_confirms_a_camera_alert(self):
        c = control()
        c.report_at("camera", *HERE, {"vehicles": 2, "person_down": True}, "Practice camera")
        merged = sos(c)
        self.assertEqual((merged["status"], merged["place"]), ("asking", "Practice camera"))
        self.assertEqual(incidents.sources_of(merged), ["camera", "bystander"])
        self.assertIsNotNone(merged["ambulance"])


class Priority(unittest.TestCase):
    def test_it_follows_what_is_known(self):
        for answers, expected in (({"breathing": "yes"}, "high"),
                                  ({"breathing": "no", "head": "yes"}, "high"),
                                  ({"breathing": "no", "head": "no", "bone": "yes"}, "medium"),
                                  ({"breathing": "no", "head": "no", "bone": "no"}, "low"),
                                  ({}, "medium")):
            c = control()
            incident = c.answer(sos(c)["id"], answers)
            self.assertEqual(incident["priority"], expected, answers)

    def test_a_person_down_on_camera_is_high(self):
        incident = control().report_at("camera", *HERE, {"person_down": True}, "Cam")
        self.assertEqual(incident["priority"], "high")


class Sos(unittest.TestCase):
    def test_a_hospital_is_asked_at_once_with_a_backup(self):
        incident = sos(control())
        self.assertEqual(incident["status"], "asking")
        self.assertEqual(incident["asking"]["name"], "Corner Clinic")
        self.assertEqual(incident["backup"]["name"], "Government Medical College Hospital")

    def test_answering_later_changes_the_door(self):
        c = control()
        incident = c.answer(sos(c)["id"], {"breathing": "no", "head": "yes"})
        self.assertEqual(incident["asking"]["name"], "Government Medical College Hospital")
        self.assertNotEqual(incident["backup"]["id"], incident["asking"]["id"])


class TurnedAway(unittest.TestCase):
    def test_this_victim_moves_on_at_once_others_wait_for_the_control_room(self):
        c = control()
        first = sos(c)
        moved = c.turned_away(first["id"], first["asking"]["id"], "emergency")
        self.assertEqual(moved["asking"]["name"], "Government Medical College Hospital")
        self.assertEqual(moved["turned_away"][0]["state"], "pending")
        self.assertEqual(sos(c, at=(13.011, 80.20))["asking"]["name"], "Corner Clinic")

        c.decide(first["id"], 0, True)
        self.assertEqual(sos(c, at=(12.99, 80.20))["asking"]["name"],
                         "Government Medical College Hospital")

    def test_a_dismissed_claim_changes_nothing_for_others(self):
        c = control()
        first = sos(c)
        c.turned_away(first["id"], first["asking"]["id"], "emergency")
        c.decide(first["id"], 0, False)
        self.assertEqual(sos(c, at=(13.011, 80.20))["asking"]["name"], "Corner Clinic")
        with self.assertRaises(incidents.IncidentError):
            c.decide(first["id"], 0, True)

    def test_only_a_hospital_that_was_offered(self):
        c = control()
        first = sos(c)
        with self.assertRaises(incidents.IncidentError):
            c.turned_away(first["id"], "osm-node-5", "emergency")
        with self.assertRaises(incidents.IncidentError):
            c.turned_away(first["id"], first["asking"]["id"], "rude")


class ComingByAuto(unittest.TestCase):
    def test_the_hospital_gets_a_heads_up_and_a_moving_estimate(self):
        c = control()
        incident = c.coming(sos(c)["id"], "auto")
        self.assertEqual(incident["coming"]["vehicle"], "auto")
        before = incident["asking"]["minutes"]
        moved = c.position(incident["id"], 13.008, 80.20)
        self.assertLess(moved["asking"]["minutes"], before)
        self.assertEqual(moved["position"]["lat"], 13.008)
        with self.assertRaises(incidents.IncidentError):
            c.coming(incident["id"], "rocket")


class Ambulances(unittest.TestCase):
    def test_a_serious_case_gets_life_support_if_it_is_nearly_as_close(self):
        units = [replace(UNITS[0], kind="BLS"), replace(UNITS[1], kind="ALS", lat=13.028)]
        c = control(units)
        self.assertEqual(sos(c, report={"injured": 4})["ambulance"]["id"], "A02")
        c = control(units)
        self.assertEqual(sos(c)["ambulance"]["id"], "A01")

    def test_upgraded_when_the_answers_show_it_is_serious(self):
        units = [replace(UNITS[0], kind="BLS"), replace(UNITS[1], kind="ALS", lat=13.028)]
        c = control(units)
        incident = c.answer(sos(c)["id"], {"breathing": "yes"})
        self.assertEqual(incident["ambulance"]["id"], "A02")


class Places(unittest.TestCase):
    def test_district_and_road_are_noted(self):
        square = [[80.0, 12.9], [80.4, 12.9], [80.4, 13.1], [80.0, 13.1], [80.0, 12.9]]
        c = control(districts=[{"name": "Chennai", "rings": [square]}],
                    named_roads=[{"label": "NH32 (GST Road)",
                                  "line": [[80.2, 12.99], [80.2, 13.01]]}])
        incident = sos(c)
        self.assertEqual((incident["district"], incident["road"]), ("Chennai", "NH32 (GST Road)"))

    def test_a_false_report_can_be_set_aside_by_the_control_room(self):
        c = control()
        incident = c.reject(sos(c)["id"])
        self.assertEqual(incident["status"], "rejected")

    def test_changes_are_passed_on(self):
        seen = []
        c = control(on_change=seen.append)
        sos(c)
        self.assertEqual(seen[-1]["status"], "asking")


if __name__ == "__main__":
    unittest.main()
