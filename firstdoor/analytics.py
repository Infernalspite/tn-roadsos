"""Looking back: response times, hotspots, clearly marked practice history, and the drill."""
import math
import secrets
import statistics
from datetime import datetime

from firstdoor import incidents, travel

STEPS = {"to_verify": ("reported", "confirmed"), "to_ask": ("reported", "asked"),
         "to_accept": ("reported", "accepted"), "to_arrive": ("accepted", "arrived")}


def _counts(values):
    found = {}
    for value in values:
        if value:
            found[value] = found.get(value, 0) + 1
    return found


def _first(incident, what):
    return next((e["t"] for e in incident["events"] if e["what"] == what), None)


def metrics(found):
    """Counts and median times from recorded incidents. No data gives no number."""
    found = [i for i in found if not i.get("merged_into")]
    out = {"total": len(found),
           "by_status": _counts(i["status"] for i in found),
           "by_source": _counts(i["source"] for i in found),
           "by_district": _counts(i.get("district") for i in found),
           "by_priority": _counts(i.get("priority") for i in found),
           "merged": sum(1 for i in found if len(i.get("reports", [])) > 1)}
    for name, (start, end) in STEPS.items():
        gaps = [_first(i, end) - _first(i, start) for i in found
                if _first(i, start) is not None and _first(i, end) is not None]
        out[name] = {"seconds": round(statistics.median(gaps)) if gaps else None, "n": len(gaps)}
    camera = [i for i in found if i["source"] in incidents.NEEDS_CONFIRMING]
    out["camera"] = {"alerts": len(camera),
                     "rejected": sum(1 for i in camera if i["status"] == "rejected")}
    return out


def hotspots(points, min_count=3, cell_m=500):
    """Spots where accidents repeat. points: lat, lon, t, road."""
    cells = {}
    for p in points:
        key = (round(p["lat"] * 111_000 / cell_m), round(p["lon"] * 108_000 / cell_m))
        cells.setdefault(key, []).append(p)
    spots = []
    for members in cells.values():
        if len(members) < min_count:
            continue
        night = sum(1 for p in members if not 8 <= datetime.fromtimestamp(p["t"]).hour < 20)
        share = night / len(members)
        note = ("Mostly after dark: check street lighting, reflectors and speed control."
                if share >= 0.6 else
                "Repeats by day: inspect the junction, signs, road surface and crossing points.")
        roads = _counts(p.get("road") for p in members)
        spots.append({"lat": round(sum(p["lat"] for p in members) / len(members), 5),
                      "lon": round(sum(p["lon"] for p in members) / len(members), 5),
                      "count": len(members), "night_share": round(share, 2),
                      "road": max(roads, key=roads.get) if roads else "", "note": note})
    return sorted(spots, key=lambda s: -s["count"])


def practice_history(towns, count, rng, now):
    """SYNTHETIC points to show how hotspots work. Never a finding. towns: (lat, lon, name)."""
    centres = rng.sample(towns, min(6, len(towns)))
    rows = []
    for n in range(count):
        clustered = n % 2 == 0
        lat, lon, _ = rng.choice(centres if clustered else towns)
        spread = 0.0008 if clustered else 0.03
        rows.append({"lat": round(lat + rng.gauss(0, spread), 5),
                     "lon": round(lon + rng.gauss(0, spread), 5),
                     "t": now - rng.uniform(0, 90 * 86400), "road": "", "synthetic": True})
    return rows


class DrillError(Exception):
    pass


class Drill:
    """"Where would you take them?" Graded by the same rule the dashboards use."""

    CATEGORIES = ("airway_bleeding", "head", "fracture")

    def __init__(self, control, towns, rng):
        self.control, self.towns, self.rng = control, towns, rng
        self.open = {}  # key -> the question and its answer

    def question(self):
        for _ in range(20):
            town = self.rng.choice(self.towns)
            category = self.rng.choice(self.CATEGORIES)
            lat, lon = town["lat"], town["lon"]
            door = self.control.suggest(lat, lon, category)
            if not door:
                continue
            others = sorted((h for h in self.control.usable_hospitals() if h.id != door["id"]),
                            key=lambda h: travel.haversine_km(lat, lon, h.lat, h.lon))[:8]
            picked = self.rng.sample(others, min(3, len(others)))
            nearest = others[0] if others else None
            if nearest and nearest not in picked:
                picked[0] = nearest
            choices = [{"id": h.id, "name": h.name,
                        "km": round(travel.haversine_km(lat, lon, h.lat, h.lon), 1)}
                       for h in picked]
            choices.append({"id": door["id"], "name": door["name"], "km": round(
                travel.haversine_km(lat, lon, door["lat"], door["lon"]), 1)})
            self.rng.shuffle(choices)
            key = secrets.token_urlsafe(8)
            if len(self.open) > 500:
                self.open.clear()
            self.open[key] = {"door": door, "category": category, "town": town["name"]}
            return {"key": key, "category": category, "town": town["name"],
                    "town_ta": town.get("ta", ""), "lat": lat, "lon": lon, "choices": choices}
        raise DrillError("no drill can be made from this map")

    def grade(self, key, chosen):
        asked = self.open.pop(key, None)
        if not asked:
            raise DrillError("that question has been answered")
        door = asked["door"]
        return {"correct": chosen == door["id"], "right": door["name"], "right_id": door["id"],
                "why": door["reason"], "basis": "phone" if door["checked"] else "map",
                "category": asked["category"], "town": asked["town"]}
