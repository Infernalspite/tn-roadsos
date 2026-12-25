"""A help chat that works offline: keywords in, numbers and the nearest places out.

Plain rules, not a language model, so it cannot make anything up.
"""
import re

from firstdoor import region

# Checked in this order: an accident outranks everything said beside it.
INTENTS = (
    ("accident", r"accident|crash|collision|hit by|got hit|fell|injur|bleed|unconscious|"
                 r"not breathing|விபத்து|அடிபட்ட|ரத்தம்|மயக்க"),
    ("free", r"free|cost|money|pay|48|scheme|insurance|இலவச|பணம்|செலவு|திட்டம்"),
    ("rights", r"witness|samaritan|trouble|court|case|my name|சாட்சி|பெயர்|வழக்கு"),
    ("towing", r"\btow|crane|breakdown|broke down|stuck|இழுவை|கிரேன்|பழுதாகி"),
    ("puncture", r"puncture|tyre|tire|flat|பஞ்சர்|டயர்"),
    ("showroom", r"showroom|dealer|service cent|ஷோரூம்"),
    ("ambulance", r"ambulance|108|ஆம்புலன்ஸ்"),
    ("police", r"police|காவல்|போலீஸ்"),
    ("hospital", r"hospital|doctor|clinic|trauma|fracture|broken|head|chest|"
                 r"மருத்துவ|ஆஸ்பத்திரி|எலும்பு|தலை"),
)
# intent -> (kind of place to list, how many)
LISTS = {"accident": ("hospital", 3), "hospital": ("hospital", 5), "police": ("police", 3),
         "ambulance": ("ambulance", 3), "puncture": ("puncture", 3), "towing": ("repair", 3),
         "showroom": ("showroom", 3)}


def intent(text):
    lowered = text.lower()
    return next((name for name, words in INTENTS if re.search(words, lowered)), None)


def usable(places):
    """Without the hospitals that are no use to someone hurt on the road."""
    return [p for p in places
            if p["kind"] != "hospital" or not {"specialist", "closed", "small"} & set(p["flags"])]


def answer(text, words, at, places):
    """{"text", "places": [place with "km"], "action": "report" or None}."""
    found = intent(text)
    if found is None:
        return {"text": words["menu"], "places": [], "action": None}
    reply, near = [words[found]], []
    if found in LISTS:
        kind, count = LISTS[found]
        if at is None:
            reply.append(words["need_place"])
        else:
            near = [{**p, "km": round(km, 1)}
                    for km, p in region.nearest(usable(places), *at, kind, count)]
    return {"text": "\n".join(reply), "places": near,
            "action": "report" if found == "accident" else None}
