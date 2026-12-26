"""Tamil Nadu from OpenStreetMap: places that help, the state outline and main roads.

Fetched once with `run.py region` and kept in data/tamilnadu/, so everything works offline.
"""
import gzip
import http.client
import json
import math
import re
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from firstdoor import data, fetch, travel

STATE = "IN-TN"
_AREA = f'area["ISO3166-2"="{STATE}"]["admin_level"="4"]->.tn;'
QUERIES = {
    "places": f'[out:json][timeout:180];{_AREA}('
              'nwr["amenity"="hospital"](area.tn);nwr["amenity"="police"](area.tn);'
              'nwr["emergency"="ambulance_station"](area.tn);nwr["amenity"="fire_station"](area.tn);'
              'nwr["shop"~"^(tyres|car_repair|motorcycle_repair|car|motorcycle)$"](area.tn);'
              'node["place"~"^(city|town)$"](area.tn););out center tags;',
    "outline": f'[out:json][timeout:180];relation["ISO3166-2"="{STATE}"]'
               '["boundary"="administrative"];out geom qt;',
    "districts": f'[out:json][timeout:240];{_AREA}relation["boundary"="administrative"]'
                 '["admin_level"="5"](area.tn);out geom qt;',
    "localities": f'[out:json][timeout:240];{_AREA}node["place"~'
                  '"^(suburb|neighbourhood|village|locality)$"]["name"](area.tn);out;',
}
# Roads are asked for in bands of latitude: one long answer keeps getting cut off.
BANDS = (7.9, 8.9, 9.8, 10.4, 10.9, 11.5, 12.1, 12.7, 13.0, 13.7)
ROAD_QUERIES = tuple(f"roads{n}" for n in range(1, len(BANDS)))
QUERIES.update({
    name: f'[out:json][timeout:180];{_AREA}way["highway"~"^(motorway|trunk|primary)$"]'
          f'(area.tn)({south},76.1,{north},80.5);out geom qt;'
    for name, south, north in zip(ROAD_QUERIES, BANDS, BANDS[1:])})
CREDIT = "© OpenStreetMap contributors, ODbL"
SHOPS = {"tyres": "puncture", "car_repair": "repair", "motorcycle_repair": "repair",
         "car": "showroom", "motorcycle": "showroom"}
# Read from names, because tags on the map are thin. None of this is a check by phone.
# Not where to take someone hurt on the road.
SPECIALIST = re.compile(
    r"\beye\b|netra|nethra|dental|homoeo|homeo|maternity|fertility|\bivf\b|ayurved|ayush|siddha|"
    r"\bsidha\b|\bunani\b|dialysis|"  # whole words: not Sidharth, not Karunanithy
    r"preventive|urolog|\bchest\b|allergy|herbal|naturopath|maka?p?peru|மகப்பேறு|^vasan\s*$|"
    r"\bskin\b|cancer|kidney|urology|mental|psychiatr|veter|vetin|diabet|physiotherap|ear nose|"
    r"\bent\b|leprosy|tuberculosis|\bt\.?b\.? |de.?addiction|child|paediatr|pediatr|obstetr|"
    r"gyna?ec|wom[ae]n|mother", re.I)
# Clinics, labs, shops and health centres: not places that take a crash.
SMALL = re.compile(r"clinic|\bscan|laborator|\blabs?\b|diagnos|pharmac|\bmedicals\b|optical|"
                   r"primary health|\bphc\b|health (sub[- ]?)?cent", re.I)
# The last line is big government hospitals whose names do not say what they are.
MAJOR = re.compile(r"(?<!para)medical college|district (head ?quarters? )?(head )?hospital|"
                   r"head ?quarters hospital|"
                   r"rajiv gandhi government general|rajaji|mahatma gandhi memorial gov|"
                   r"royapettah gov|stanley", re.I)
GOVERNMENT = re.compile(r"\bgovt\b|gove?r?n?ment|\bg\.?h\.?\b|district (head ?quarters? )?hospital|"
                        r"head ?quarters hospital|taluk|அரசு", re.I)
TOWN_REACH_KM = 40
TRIES = 4  # the public server is shared and drops long answers now and then


def build_request(name):
    return urllib.request.Request(
        fetch.OVERPASS, data=urllib.parse.urlencode({"data": QUERIES[name]}).encode(),
        headers={"User-Agent": travel.USER_AGENT, "Accept-Encoding": "gzip"})


def download(name, say=print, opener=urllib.request.urlopen, sleep=time.sleep):
    for attempt in range(1, TRIES + 1):
        try:
            with opener(build_request(name), timeout=330) as response:
                body = response.read()
            say(f"  {name}: {len(body) / 1e6:.1f} MB received")
            if body[:2] == b"\x1f\x8b":
                body = gzip.decompress(body)
            return json.loads(body)
        except (OSError, ValueError, EOFError, http.client.HTTPException) as err:
            say(f"  {name}: attempt {attempt} of {TRIES} failed ({type(err).__name__})")
            if attempt == TRIES:
                raise data.DataError(f"Overpass did not answer for {name} ({err}). "
                                     "Wait and run again.")
            sleep(20 * attempt)


def _kind(tags):
    if tags.get("amenity") in ("hospital", "police"):
        return tags["amenity"]
    if tags.get("emergency") == "ambulance_station":
        return "ambulance"
    if tags.get("amenity") == "fire_station":
        return "fire"
    if tags.get("shop") in SHOPS:
        return SHOPS[tags["shop"]]
    if tags.get("place") in ("city", "town"):
        return "town"
    return None


def _flags(name, emergency="", operator=""):
    """What a hospital's name and tags say about it."""
    if emergency == "no":
        return ["closed"]
    if SPECIALIST.search(name):
        return ["specialist"]
    found = []
    if GOVERNMENT.search(name) or operator in ("government", "public"):
        found.append("govt")
    if not name.strip() or SMALL.search(name):
        return found + ["small"]
    if MAJOR.search(name):
        found.append("major")
    elif emergency == "yes":
        found.append("emergency")
    return found


def _hospital(place):
    """Flags are worked out again on loading, so a better rule needs no new download."""
    if place["kind"] == "hospital":
        place["flags"] = _flags(f"{place['name']} {place['ta']}", place.get("emergency", ""),
                                place.get("operator", ""))
    return place


def _address(tags):
    if tags.get("addr:full"):
        return tags["addr:full"].strip()
    street = " ".join(filter(None, (tags.get("addr:housenumber"), tags.get("addr:street"))))
    town = " ".join(filter(None, (tags.get("addr:city") or tags.get("addr:suburb"),
                                  tags.get("addr:postcode"))))
    return ", ".join(filter(None, (street, town)))


def parse_places(answer):
    found = []
    for element in answer.get("elements", []):
        tags = element.get("tags", {})
        where = element.get("center", element)
        kind = _kind(tags)
        if not kind or "lat" not in where or "lon" not in where:
            continue
        name = (tags.get("name:en") or tags.get("name") or "").strip()
        if kind == "town" and not name:
            continue
        phone = tags.get("phone") or tags.get("contact:phone") or tags.get("contact:mobile") or ""
        place = {
            "id": f"osm-{element['type']}-{element['id']}", "kind": kind, "name": name,
            "ta": tags.get("name:ta", ""), "lat": round(where["lat"], 5),
            "lon": round(where["lon"], 5), "phone": phone.split(";")[0].strip(), "flags": [],
        }
        if kind == "hospital":
            place["emergency"] = tags.get("emergency", "")
            place["operator"] = tags.get("operator:type", "")
            if _address(tags):
                place["address"] = _address(tags)
        found.append(_hospital(place))
    return found


def _off_line(p, a, b):
    """How far point p is from the line a-b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    if dx == dy == 0:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    return abs(dy * p[0] - dx * p[1] + b[0] * a[1] - b[1] * a[0]) / math.hypot(dx, dy)


def simplify(points, tolerance):
    """Douglas-Peucker, without recursion."""
    keep = {0, len(points) - 1}
    spans = [(0, len(points) - 1)]
    while spans:
        first, last = spans.pop()
        worst, at = 0, None
        for i in range(first + 1, last):
            off = _off_line(points[i], points[first], points[last])
            if off > worst:
                worst, at = off, i
        if at is not None and worst > tolerance:
            keep.add(at)
            spans += [(first, at), (at, last)]
    return [points[i] for i in sorted(keep)]


def _line(geometry):
    return [[round(p["lon"], 4), round(p["lat"], 4)] for p in geometry]


def parse_roads(answer, tolerance=0.001):
    lines = (simplify(_line(e["geometry"]), tolerance)
             for e in answer.get("elements", []) if len(e.get("geometry", [])) > 1)
    return [line for line in lines if len(line) > 1]


def parse_outline(answer, tolerance=0.004):
    """The outer rings, joined up from the boundary's pieces."""
    pieces = [_line(m["geometry"])
              for e in answer.get("elements", []) for m in e.get("members", [])
              if m.get("type") == "way" and m.get("role") in ("outer", "") and m.get("geometry")]
    ends = {}
    for number, piece in enumerate(pieces):
        for point in (piece[0], piece[-1]):
            ends.setdefault(tuple(point), []).append(number)
    used, rings = set(), []
    for start, piece in enumerate(pieces):
        if start in used:
            continue
        used.add(start)
        ring = list(piece)
        while ring[0] != ring[-1]:
            following = next((n for n in ends[tuple(ring[-1])] if n not in used), None)
            if following is None:
                break
            used.add(following)
            piece = pieces[following]
            ring += (piece if piece[0] == ring[-1] else piece[::-1])[1:]
        ring = simplify(ring, tolerance)
        if len(ring) > 3:
            rings.append(ring)
    return rings


def _inside(ring, lat, lon):
    """Ray casting; ring points are [lon, lat]."""
    inside = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        if (y1 > lat) != (y2 > lat) and lon < x1 + (lat - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def parse_districts(answer, outline=None):
    """[{"name", "ta", "rings"}]; neighbouring states' districts are left out."""
    found = []
    for element in answer.get("elements", []):
        tags = element.get("tags", {})
        name = (tags.get("name:en") or tags.get("name") or "").removesuffix(" District").strip()
        rings = parse_outline({"elements": [element]}, tolerance=0.004)
        if not name or not rings:
            continue
        if outline:
            points = max(rings, key=len)[:-1]
            inside = sum(any(_inside(o, lat, lon) for o in outline) for lon, lat in points)
            middle_lon = sum(p[0] for p in points) / len(points)
            middle_lat = sum(p[1] for p in points) / len(points)
            if not (any(_inside(o, middle_lat, middle_lon) for o in outline)
                    or inside > len(points) * 0.8):
                continue
        found.append({"name": name, "ta": tags.get("name:ta", ""), "rings": rings})
    return sorted(found, key=lambda d: d["name"])


def district_of(districts, lat, lon):
    return next((d["name"] for d in districts if any(_inside(r, lat, lon) for r in d["rings"])), "")


def parse_localities(answer):
    found = []
    for element in answer.get("elements", []):
        tags = element.get("tags", {})
        name = (tags.get("name:en") or tags.get("name") or "").strip()
        if name and "lat" in element:
            found.append({"name": name, "ta": tags.get("name:ta", ""),
                          "lat": round(element["lat"], 5), "lon": round(element["lon"], 5)})
    return found


def parse_named_roads(answer, tolerance=0.001):
    """[{"label": "NH32 (GST Road)", "line": [[lon, lat], ...]}]"""
    found = []
    for element in answer.get("elements", []):
        tags = element.get("tags", {})
        ref, name = tags.get("ref", ""), tags.get("name:en") or tags.get("name", "")
        label = f"{ref} ({name})" if ref and name else ref or name
        if label and len(element.get("geometry", [])) > 1:
            found.append({"label": label, "line": simplify(_line(element["geometry"]), tolerance)})
    return found


def road_at(named, lat, lon, reach_km=0.3):
    """The name of the main road this spot is on, or ""."""
    kx, ky = 111.32 * math.cos(math.radians(lat)), 110.57
    reach_lat, reach_lon = reach_km / ky, reach_km / kx
    best, label = reach_km, ""
    for road in named:
        for (x1, y1), (x2, y2) in zip(road["line"], road["line"][1:]):
            if (min(y1, y2) - reach_lat > lat or max(y1, y2) + reach_lat < lat
                    or min(x1, x2) - reach_lon > lon or max(x1, x2) + reach_lon < lon):
                continue
            ax, ay, bx, by = (x1 - lon) * kx, (y1 - lat) * ky, (x2 - lon) * kx, (y2 - lat) * ky
            dx, dy = bx - ax, by - ay
            t = 0 if dx == dy == 0 else max(0, min(1, -(ax * dx + ay * dy) / (dx * dx + dy * dy)))
            off = math.hypot(ax + t * dx, ay + t * dy)
            if off <= best:
                best, label = off, road["label"]
    return label


def nearest(places, lat, lon, kind, count=5):
    """[(km, place)], closest first."""
    found = sorted(((travel.haversine_km(lat, lon, p["lat"], p["lon"]), p)
                    for p in places if p["kind"] == kind), key=lambda pair: (pair[0], pair[1]["id"]))
    return found[:count]


def spot_name(places, lat, lon):
    town = nearest(places, lat, lon, "town", 1)
    if town and town[0][0] <= TOWN_REACH_KM:
        return f"Near {town[0][1]['name']}"
    return f"{lat:.3f}, {lon:.3f}"


def ambulance_bases(places, count=150):
    """SIMULATED units, spread over government hospitals. Real 108 positions are not public."""
    hospitals = [p for p in places if p["kind"] == "hospital" and "govt" in p["flags"]
                 and "small" not in p["flags"]]
    hospitals = hospitals or [p for p in places if p["kind"] == "hospital"]
    if not hospitals:
        return []
    hospitals.sort(key=lambda p: ("major" not in p["flags"], p["id"]))
    chosen = [hospitals[0]]
    gap = [travel.haversine_km(p["lat"], p["lon"], chosen[0]["lat"], chosen[0]["lon"])
           for p in hospitals]
    while len(chosen) < min(count, len(hospitals)):
        at = max(range(len(hospitals)), key=gap.__getitem__)
        chosen.append(hospitals[at])
        gap = [min(g, travel.haversine_km(p["lat"], p["lon"], hospitals[at]["lat"],
                                          hospitals[at]["lon"]))
               for g, p in zip(gap, hospitals)]
    units = []
    for number, p in enumerate(chosen, 1):
        town = spot_name(places, p["lat"], p["lon"]).removeprefix("Near ")
        # a SIMULATED mix, not the real fleet's: every fourth unit, and any at a major hospital
        kind = "ALS" if "major" in p["flags"] or number % 4 == 0 else "BLS"
        units.append(data.Ambulance(f"A{number:02d}", f"SIMULATED 108 unit, {town}",
                                    p["lat"], p["lon"], kind))
    return units


@dataclass
class Region:
    places: list
    outline: list
    roads: list
    fetched: str
    districts: list = field(default_factory=list)
    localities: list = field(default_factory=list)
    named_roads: list = field(default_factory=list)


LAYERS = ("districts", "localities", "named_roads")


def save_layer(folder, name, items, fetched):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    _write(folder / f"{name}.json",
           {"source": f"OpenStreetMap, {CREDIT}", "fetched": fetched, "items": items})


def _write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def save(folder, places, outline, roads, fetched):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    about = {"source": f"OpenStreetMap, {CREDIT}", "fetched": fetched}
    _write(folder / "places.json", {**about, "places": places})
    _write(folder / "outline.json", {**about, "rings": outline})
    _write(folder / "roads.json", {**about, "lines": roads})


def load(folder):
    folder = Path(folder)
    try:
        read = lambda name: json.loads((folder / name).read_text(encoding="utf-8"))
        stored = read("places.json")
        found = Region([_hospital(p) for p in stored["places"]], read("outline.json")["rings"],
                       read("roads.json")["lines"], stored["fetched"])
        for layer in LAYERS:
            if (folder / f"{layer}.json").is_file():
                setattr(found, layer, read(f"{layer}.json")["items"])
        return found
    except (OSError, ValueError, KeyError) as err:
        raise data.DataError(f"no Tamil Nadu map data in {folder} ({err}). "
                             "With internet, run.py region fetches it once.")
