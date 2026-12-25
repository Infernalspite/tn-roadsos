import unittest
from pathlib import Path

from firstdoor import cards
from firstdoor.data import Stand
from tests.helpers import config, hospital, toy_table

ROOT = Path(__file__).resolve().parents[1]
STAND = Stand("S", "Clock Tower Stand", 12.0, 77.0)


def named():
    return [
        hospital("near", name="Near Clinic", emergency="yes"),
        hospital("mid", name="Mid & Sons <Hospital>", checked_days_ago=4, emergency="yes",
                 ct="yes", neuro="yes", ortho="yes", neuro_night="no"),
        hospital("far", name="Far Trauma Centre", emergency="yes", ct="yes", neuro="yes"),
    ]


def render(hospitals=None, synthetic=False, table=None, **cfg):
    return cards.card_html(STAND, hospitals or named(), table or toy_table(), config(**cfg),
                           cards.load_strings(ROOT, "en"), synthetic)


def sides(page):
    front, back = page.split('<section class="sheet night">')
    return front, back


class CardTest(unittest.TestCase):
    def test_four_up_front_is_day_back_is_night(self):
        page = render()
        self.assertEqual(page.count('class="card"'), 8)
        front, back = sides(page)
        self.assertIn("DAY", front)
        self.assertNotIn("then:", front)
        self.assertIn("NIGHT", back)
        self.assertIn("then: Far Trauma Centre", back)

    def test_shows_name_minutes_and_backup(self):
        front, _ = sides(render())
        self.assertIn("Near Clinic", front)
        self.assertIn("8 min", front)
        self.assertIn("If closed or refused:", front)

    def test_hospital_names_are_escaped(self):
        page = render()
        self.assertIn("Mid &amp; Sons &lt;Hospital&gt;", page)
        self.assertNotIn("<Hospital>", page)

    def test_footer_and_oldest_checked_date_used(self):
        front, _ = sides(render())
        for text in ("Police cannot force you to give your name.", "Clock Tower Stand",
                     "checked 21 Dec 2026", "STUDENT PROTOTYPE", "not an official notice",
                     "OpenStreetMap contributors", "not yet reviewed by a doctor"):
            self.assertIn(text, front)

    def test_reviewed_cards_drop_the_doctor_note(self):
        self.assertNotIn("not yet reviewed", render(doctor_reviewed=True))

    def test_estimated_times_say_so(self):
        self.assertNotIn("estimate", render().split("<body>")[1])
        table = toy_table()
        table.set("S", "near", 8, 3, "estimate")
        self.assertIn("straight-line estimates", render(table=table))

    def test_synthetic_data_is_stamped_on_every_card(self):
        self.assertEqual(render(synthetic=True).count("SYNTHETIC DATA"), 8)

    def test_nothing_checked_says_call_112(self):
        page = render([hospital("near", name="Near Clinic", emergency="unknown")])
        self.assertIn("No checked emergency nearby. Call 112.", page)
        self.assertNotIn("Near Clinic", page)


if __name__ == "__main__":
    unittest.main()
