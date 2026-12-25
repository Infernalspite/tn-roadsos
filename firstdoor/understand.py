"""Reads a report typed or spoken in Tamil, English or a mix of both.

Written rules, not a language model. What it finds is shown to the person to confirm;
nothing is sent from a guess.
"""
import re

from firstdoor import travel

NUMBERS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "oru": 1, "onnu": 1, "rendu": 2, "irandu": 2, "moonu": 3, "moonru": 3,
    "naalu": 4, "nalu": 4, "anju": 5, "ஒரு": 1, "ஒருவர்": 1, "ஒன்று": 1, "ரெண்டு": 2,
    "இரண்டு": 2, "இருவர்": 2, "மூன்று": 3, "மூணு": 3, "மூவர்": 3, "நான்கு": 4, "நாலு": 4,
    "ஐந்து": 5, "அஞ்சு": 5,
}
PEOPLE = r"(?:per\b|peru|people|persons?\b|injured|victims?|பேர்)"
NAMED_PEOPLE = {"ஒருவர்": 1, "இருவர்": 2, "மூவர்": 3}
VEHICLES = [
    ("two-wheeler", r"bike|two.?wheeler|scooter|motor ?cycle|பைக்|ஸ்கூட்டர்|இருசக்கர"),
    ("car", r"\bcar\b|\bகார்"),
    ("lorry", r"lorry|truck|லாரி"),
    ("bus", r"\bbus\b(?!\s*(?:stand|stop|station|nilayam))|பஸ்(?!\s*(?:ஸ்டாண்ட்|ஸ்டாப்|நிலைய))|"
            r"பேருந்து(?!\s*(?:நிலைய|நிறுத்த))"),
    ("auto", r"\bauto\b|autorickshaw|ஆட்டோ"),
    ("van", r"\bvan\b|வேன்"),
]
SIGNS = [
    ("bleeding", r"bleed|blood|\brat(?:h|t|th|hth)?am|ரத்த|இரத்த"),
    ("breathing", r"breath|moochu|moocchu|மூச்சு"),
    ("unconscious", r"unconscious|not awake|fainted|mayakk?am|மயக்க|சுயநினைவு"),
    ("head", r"\bhead\b|thalai|mandai|தலை|மண்டை"),
    ("bone", r"\bbone|fracture|broken (?:leg|arm|hand)|elumbu|எலும்பு|உடைஞ்|முறிவு"),
]
ACCIDENT = (r"accident|crash|collision|\bhit\b|fell|skid|adi ?pattu|vibathu|விபத்து|"
            r"மோதி|மோதல்|ஆக்சிடென்ட்")


class PlaceIndex:
    """Town, area and village names, in both scripts."""

    def __init__(self, places):
        """places: dicts with name, ta, lat, lon and rank (1 town, 2 area, 3 village)."""
        self.names = {}
        for p in places:
            for name in {p["name"].lower(), p.get("ta", "")}:
                if len(name) >= 3:
                    self.names.setdefault(name, []).append(p)
        self.tamil = sorted((n for n in self.names if re.search("[\u0b80-\u0bff]", n)),
                            key=len, reverse=True)
        self.longest = max((len(n.split()) for n in self.names), default=1)

    def _best(self, name, at):
        found = self.names[name]
        if at:
            return min(found, key=lambda p: travel.haversine_km(*at, p["lat"], p["lon"]))
        return min(found, key=lambda p: (p["rank"], p["lat"]))

    def find(self, text, at=None):
        words = re.findall("[\\w\u0b80-\u0bff]+", text.lower())
        for size in range(min(self.longest, len(words)), 0, -1):
            matches = [" ".join(words[i:i + size]) for i in range(len(words) - size + 1)]
            matches = [m for m in matches if m in self.names]
            if matches:
                chosen = min((self._best(m, at) for m in matches), key=lambda p: p["rank"])
                return {k: chosen[k] for k in ("name", "ta", "lat", "lon")}
        for word in words:  # Tamil adds endings: கிண்டியில் is "in Guindy"
            name = next((n for n in self.tamil if word.startswith(n.rstrip("\u0bcd"))), None)
            if name:
                chosen = self._best(name, at)
                return {k: chosen[k] for k in ("name", "ta", "lat", "lon")}
        return None


def _injured(text):
    number = "|".join(sorted(map(re.escape, NUMBERS), key=len, reverse=True)) + r"|\d{1,2}"
    found = re.search(rf"(?<![\w])({number})\s*{PEOPLE}", text)
    if found:
        word = found.group(1)
        return int(word) if word.isdigit() else NUMBERS[word]
    return next((n for word, n in NAMED_PEOPLE.items() if word in text), None)


def parse(text, index, at=None):
    lowered = text.lower()
    signs = [name for name, words in SIGNS if re.search(words, lowered)]
    answers = {}
    if "bleeding" in signs or "breathing" in signs:
        answers["breathing"] = "yes"
    if "head" in signs and "breathing" not in answers:
        answers["head"] = "yes"
    if "bone" in signs and not answers:
        answers["bone"] = "yes"
    injured = _injured(lowered)
    return {
        "place": index.find(text, at), "injured": injured,
        "vehicles": [name for name, words in VEHICLES if re.search(words, lowered)],
        "signs": signs, "answers": answers,
        "accident": bool(re.search(ACCIDENT, lowered) or signs),
    }
