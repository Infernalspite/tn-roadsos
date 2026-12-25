"""Phone checks typed by the control room or a hospital desk, and whom to phone next."""
import functools

from firstdoor import data, travel

FRESH_DAYS = 30
NEAR_KM = 15
NO_USE = {"specialist", "closed", "small"}
WORTH_CHECKING = {"major", "emergency", "govt"}


def clean_caps(given):
    """Only the known capabilities, each yes, no or unknown."""
    caps = {}
    for c in data.CAPABILITIES:
        for p in data.PERIODS:
            value = given.get(f"{c}_{p}", "unknown")
            if value not in data.VALUES:
                raise data.DataError(f"{c}_{p} is yes, no or unknown")
            caps[f"{c}_{p}"] = value
    return caps


def row(place, check):
    """A hospital as the destination rule reads it."""
    return data.Hospital(
        id=place["id"], name=place["name"] or "Unnamed hospital", lat=place["lat"],
        lon=place["lon"], phone=place["phone"], caps=dict(check["caps"]),
        source="phone check", checked_by=check["checked_by"],
        checked_on=data.parse_date(check["checked_on"], "phone check"))


def rows(store, places):
    by_id = {p["id"]: p for p in places}
    return [row(by_id[hid], check) for hid, check in store.checks().items() if hid in by_id]


def _candidates(places):
    return [p for p in places if p["kind"] == "hospital" and WORTH_CHECKING & set(p["flags"])
            and not NO_USE & set(p["flags"])]


@functools.lru_cache(maxsize=4)
def _depends(hospitals, towns):
    """How many towns have each hospital among their two nearest candidates."""
    count = {}
    for lat, lon in towns:
        near = sorted(hospitals, key=lambda h: travel.haversine_km(lat, lon, h[1], h[2]))[:2]
        for hid, _, _ in near:
            count[hid] = count.get(hid, 0) + 1
    return count


def call_next(places, latest, incidents, today, limit=8):
    """The hospitals whose unknown or old status matters most, with the reason."""
    candidates = _candidates(places)
    depends = _depends(tuple((p["id"], p["lat"], p["lon"]) for p in candidates),
                       tuple((p["lat"], p["lon"]) for p in places if p["kind"] == "town"))
    listed = []
    for h in candidates:
        check = latest.get(h["id"])
        days = (today - data.parse_date(check["checked_on"], "check")).days if check else None
        age = 1.0 if days is None or days > FRESH_DAYS else days / FRESH_DAYS
        near = sum(1 for i in incidents
                   if travel.haversine_km(i["lat"], i["lon"], h["lat"], h["lon"]) <= NEAR_KM)
        score = (depends.get(h["id"], 0) + 5 * near + 1) * age
        if not score:
            continue
        said = "never checked" if days is None else f"checked {days} days ago"
        listed.append({"id": h["id"], "name": h["name"], "phone": h["phone"],
                       "score": round(score, 1), "towns": depends.get(h["id"], 0),
                       "incidents": near,
                       "why": f"Towns relying on it: {depends.get(h['id'], 0)}, recent "
                              f"accidents nearby: {near}, {said}"})
    listed.sort(key=lambda r: (-r["score"], not r["phone"], r["id"]))  # ties: one you can ring
    return listed[:limit]
