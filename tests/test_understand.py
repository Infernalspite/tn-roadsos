import unittest

from firstdoor import understand

PLACES = [
    {"name": "Guindy", "ta": "கிண்டி", "lat": 13.0067, "lon": 80.2206, "rank": 2},
    {"name": "Tambaram", "ta": "தாம்பரம்", "lat": 12.925, "lon": 80.115, "rank": 1},
    {"name": "Anna Nagar", "ta": "", "lat": 13.085, "lon": 80.21, "rank": 2},
    {"name": "Kovil", "ta": "", "lat": 10.0, "lon": 78.0, "rank": 3},
    {"name": "Kovil", "ta": "", "lat": 13.0, "lon": 80.2, "rank": 3},
]
index = understand.PlaceIndex(PLACES)


def read(text, at=None):
    return understand.parse(text, index, at)


class Reading(unittest.TestCase):
    def test_the_tanglish_example(self):
        found = read("Guindy bridge pakkathula accident aagiduchu. Rendu per injured.")
        self.assertEqual(found["place"]["name"], "Guindy")
        self.assertEqual(found["injured"], 2)
        self.assertTrue(found["accident"])

    def test_tamil_script_with_endings(self):
        found = read("கிண்டியில் விபத்து. மூன்று பேர் காயம். ரத்தம் வருகிறது.")
        self.assertEqual(found["place"]["name"], "Guindy")
        self.assertEqual(found["injured"], 3)
        self.assertIn("bleeding", found["signs"])

    def test_english_signs_and_vehicles(self):
        found = read("Bike and lorry crash near Anna Nagar, 1 person unconscious, head injury")
        self.assertEqual(found["place"]["name"], "Anna Nagar")
        self.assertEqual(found["injured"], 1)
        self.assertEqual(found["vehicles"], ["two-wheeler", "lorry"])
        self.assertEqual(found["signs"], ["unconscious", "head"])

    def test_suggested_answers_are_only_suggestions(self):
        found = read("moochu vida mudiyala, ratham")
        self.assertEqual(found["answers"], {"breathing": "yes"})
        found = read("thalai adi, mayakkam")
        self.assertEqual(found["answers"], {"head": "yes"})
        self.assertEqual(read("accident")["answers"], {})

    def test_the_same_name_twice_takes_the_one_near_you(self):
        self.assertEqual(read("accident near Kovil", at=(13.01, 80.2))["place"]["lat"], 13.0)

    def test_nothing_is_guessed(self):
        found = read("hello")
        self.assertIsNone(found["place"])
        self.assertIsNone(found["injured"])
        self.assertFalse(found["accident"])


class Everyday(unittest.TestCase):
    index = understand.PlaceIndex([])

    def test_the_usual_spellings_of_blood(self):
        for text in ("ratham varudhu", "raththam", "rattham pogudhu"):
            self.assertEqual(understand.parse(text, self.index)["signs"], ["bleeding"], text)

    def test_a_bus_stand_is_a_place_not_a_bus(self):
        for text in ("accident near the bus stand", "bus stop pakkathula accident",
                     "பேருந்து நிலையம் அருகே விபத்து", "பஸ் ஸ்டாண்ட் அருகே விபத்து"):
            self.assertEqual(understand.parse(text, self.index)["vehicles"], [], text)
        self.assertEqual(understand.parse("bus hit a bike near the bus stand", self.index)["vehicles"],
                         ["two-wheeler", "bus"])

if __name__ == "__main__":
    unittest.main()
