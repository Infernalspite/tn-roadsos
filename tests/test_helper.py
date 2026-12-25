"""The offline help chat: keywords in, nearest help and numbers out."""
import json
import unittest
from pathlib import Path

from firstdoor import helper
from tests.sample_region import PLACES

ROOT = Path(__file__).resolve().parents[1]
WORDS = {code: json.loads((ROOT / "strings" / f"{code}.json").read_text("utf-8"))["helper"]
         for code in ("en", "ta")}
HERE = (13.000, 80.20)


def ask(text, lang="en", at=HERE):
    return helper.answer(text, WORDS[lang], at, PLACES)


def names(reply):
    return [p["name"] for p in reply["places"]]


class Intents(unittest.TestCase):
    def test_an_accident_gets_the_number_the_hospital_and_the_report_button(self):
        reply = ask("there is an accident, a man is bleeding")
        self.assertEqual(reply["action"], "report")
        self.assertIn("108", reply["text"])
        self.assertEqual(names(reply)[0], "Corner Clinic")
        self.assertNotIn("Sankara Eye Hospital", names(reply))

    def test_each_service(self):
        self.assertEqual(names(ask("nearest police station")), ["Guindy Police Station"])
        self.assertEqual(names(ask("I have a flat tyre")), ["Ravi Tyres"])
        self.assertEqual(names(ask("bike showroom")), ["City Bikes"])
        towing = ask("need towing")
        self.assertIn("1033", towing["text"])
        self.assertEqual(names(towing), ["Anna Motors"])
        self.assertIn("108", ask("ambulance")["text"])
        self.assertIn("Corner Clinic", names(ask("which hospital is near")))

    def test_money_and_rights(self):
        self.assertIn("48", ask("is treatment free?")["text"])
        self.assertIn("name", ask("will police trouble me as a witness")["text"])

    def test_tamil(self):
        reply = ask("அருகில் மருத்துவமனை", "ta")
        self.assertEqual(names(reply)[0], "Corner Clinic")
        self.assertRegex(reply["text"], "[\u0b80-\u0bff]")
        self.assertEqual(ask("விபத்து", "ta")["action"], "report")

    def test_without_a_location_it_asks_for_one_and_still_gives_numbers(self):
        reply = ask("accident", at=None)
        self.assertEqual(reply["places"], [])
        self.assertIn("108", reply["text"])
        self.assertIn(WORDS["en"]["need_place"], reply["text"])

    def test_anything_else_says_what_it_can_do(self):
        reply = ask("what is the weather")
        self.assertEqual((reply["text"], reply["places"]), (WORDS["en"]["menu"], []))


if __name__ == "__main__":
    unittest.main()
