"""Incidents at any spot in Tamil Nadu."""
import tempfile
import unittest

from firstdoor import area, incidents
from tests.sample_region import PLACES, UNITS, cfg, checked

HERE = (13.000, 80.20)


def control(rows=(), state=None, **options):
    return area.AreaControl(PLACES, list(rows), cfg(), UNITS, state=state, **options)


def asked(c, at=HERE, **answers):
    iid = c.report_at("bystander", *at)["id"]
    return c.answer(iid, answers)


class Reporting(unittest.TestCase):
    def test_a_report_is_placed_named_and_given_an_ambulance(self):
        incident = control().report_at("bystander", *HERE)
        self.assertEqual((incident["place"], incident["status"]), ("Near Guindy", "confirmed"))
        self.assertEqual((incident["lat"], incident["lon"]), HERE)
        self.assertEqual(incident["ambulance"]["id"], "A01")

    def test_a_camera_alert_waits_for_a_person_and_keeps_the_camera_name(self):
        incident = control().report_at("camera", *HERE, name="Practice camera")
        self.assertEqual((incident["place"], incident["status"], incident["ambulance"]),
                         ("Practice camera", "alert", None))

    def test_only_places_in_tamil_nadu(self):
        with self.assertRaisesRegex(incidents.IncidentError, "Tamil Nadu"):
            control().report_at("bystander", 19.07, 72.87)
        with self.assertRaises(incidents.IncidentError):
            control().report_at("bystander", float("nan"), 80.2)


class Unchecked(unittest.TestCase):
    """No hospital has been phoned: the map decides, and says so."""

    def test_a_clinic_is_never_the_destination(self):
        clinic = {**PLACES[0], "id": "osm-node-50", "name": "Tiny Clinic", "lat": 13.0001,
                  "flags": ["small"]}
        c = area.AreaControl([clinic, *PLACES], [], cfg(), UNITS)
        self.assertEqual(asked(c, breathing="yes")["asking"]["name"], "Corner Clinic")

    def test_bleeding_goes_to_the_nearest_that_takes_injuries(self):
        incident = asked(control(), breathing="yes")
        door = incident["asking"]
        self.assertEqual(door["name"], "Corner Clinic")  # not the eye hospital, not the closed one
        self.assertEqual((door["checked"], door["phone"], door["lat"]), (False, "044 1111", 13.010))
        self.assertIn("Not checked by phone", incident["reason"])

    def test_a_head_injury_goes_a_little_farther_for_a_major_hospital(self):
        incident = asked(control(), breathing="no", head="yes")
        self.assertEqual(incident["asking"]["name"], "Government Medical College Hospital")
        self.assertEqual(incident["nearest"]["name"], "Corner Clinic")

    def test_a_major_hospital_too_far_comes_second(self):
        c = control()
        c.cfg.T_minutes = 5
        incident = asked(c, breathing="no", head="yes")
        self.assertEqual(incident["asking"]["name"], "Corner Clinic")
        self.assertEqual(incident["then"]["name"], "Government Medical College Hospital")

    def test_a_refusal_moves_on_and_a_full_emergency_is_skipped_until_restored(self):
        c = control()
        first = asked(c, breathing="yes")
        again = c.reply(first["id"], first["asking"]["id"], False, "emergency")
        self.assertEqual(again["asking"]["name"], "Government Medical College Hospital")
        elsewhere = (13.0, 80.204)  # 430 m off: another crash
        self.assertEqual(asked(c, at=elsewhere, breathing="yes")["asking"]["name"],
                         "Government Medical College Hospital")
        c.restore(first["asking"]["id"])
        later = (13.0, 80.196)
        self.assertEqual(asked(c, at=later, breathing="yes")["asking"]["name"], "Corner Clinic")


class Checked(unittest.TestCase):
    def test_phone_checked_facts_are_used_first(self):
        rows = [checked(1, emergency="yes")]
        incident = asked(control(rows), breathing="no", head="yes")
        self.assertEqual(incident["asking"]["name"], "Corner Clinic")
        self.assertEqual((incident["asking"]["checked"], incident["asking"]["checked_on"]),
                         (True, "2026-12-25"))

    def test_rows_from_outside_tamil_nadu_are_left_out(self):
        row = checked(99, emergency="yes")
        row.lat, row.lon = 22.5, 77.5
        self.assertNotIn(row.id, control([row]).by_id)

    def test_an_old_check_no_longer_counts(self):
        row = checked(1, emergency="yes")
        row.checked_on = row.checked_on.replace(month=1, day=1)
        self.assertFalse(asked(control([row]), breathing="yes")["asking"]["checked"])


class ControlRoom(unittest.TestCase):
    def test_the_operator_can_ask_another_hospital(self):
        c = control()
        iid = c.report_at("112", *HERE)["id"]
        incident = c.redirect(iid, "osm-node-5")
        self.assertEqual((incident["status"], incident["asking"]["name"], incident["category"]),
                         ("asking", "Far General Hospital", "unsure"))
        with self.assertRaisesRegex(incidents.IncidentError, "no hospital"):
            c.redirect(iid, "osm-node-6")

    def test_incidents_survive_a_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = asked(control(state=tmp), breathing="yes")
            back = control(state=tmp).all()
            self.assertEqual([(i["id"], i["asking"]["name"]) for i in back],
                             [(first["id"], "Corner Clinic")])

    def test_incidents_saved_by_the_old_town_version_are_left_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            asked(control(state=tmp), breathing="yes")
            path = f"{tmp}/incidents.json"
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text.replace('"@13.00000,80.20000"', '"C01"'))
            self.assertEqual(control(state=tmp).all(), [])


if __name__ == "__main__":
    unittest.main()
