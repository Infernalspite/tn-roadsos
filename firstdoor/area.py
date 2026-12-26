"""Incidents at any spot in Tamil Nadu.

Where a hospital near the crash has been phoned, the destination rule in engine.py decides,
exactly as on the printed card. Where none has, the map decides and every screen says
"not checked by phone".
"""
import math
from datetime import datetime

from firstdoor import data, engine, incidents, region, routing, travel

# South, north, west, east of Tamil Nadu.
BOUNDS = (7.9, 13.7, 76.1, 80.5)
MERGE_METRES, MERGE_SECONDS = 250, 15 * 60  # assumption: closer than this is one crash
CHECKED_REACH_KM = 30  # assumption: beyond this a phone-checked hospital is not "near"
BEST_FOR = ("head", "fracture")  # injuries worth a few extra minutes
NO_USE = {"specialist", "closed", "small"}


def spot_id(lat, lon):
    return f"@{lat:.5f},{lon:.5f}"


def spot(place_id):
    """(lat, lon) for an "@lat,lon" id inside Tamil Nadu, otherwise None."""
    try:
        lat, lon = (float(part) for part in place_id.removeprefix("@").split(","))
    except (ValueError, AttributeError):
        return None
    south, north, west, east = BOUNDS
    if not place_id.startswith("@") or not (south <= lat <= north and west <= lon <= east):
        return None
    return lat, lon


class Estimates:
    """Stands in for the travel table: road times where fetched, else straight-line estimates."""

    def __init__(self, points, router):
        self.points, self.router = points, router

    def _point(self, pid):
        return spot(pid) or self.points[pid]

    def _road(self, origin, destination):
        a, b = self._point(origin), self._point(destination)
        if not spot(origin):  # an ambulance base: the road time was asked from the scene
            a, b = b, a
        return self.router.cached(a, b)

    def minutes(self, origin, destination):
        road = self._road(origin, destination)
        if road is not None:
            return road
        return travel.estimate(self._point(origin), self._point(destination))[0]

    def source(self, origin, destination):
        return "estimate" if self._road(origin, destination) is None else "road"


class Spots:
    """Stands in for the list of named places: any spot in the state is one."""

    def __init__(self, places):
        self.places = places

    def __contains__(self, place_id):
        return spot(place_id) is not None

    def __getitem__(self, place_id):
        lat, lon = spot(place_id)
        return data.Site(place_id, region.spot_name(self.places, lat, lon), lat, lon)


def _hospitals(places, checked):
    """Every hospital on the map, with the phone-checked rows laid over them."""
    unknown = {f"{c}_{p}": "unknown" for c in data.CAPABILITIES for p in data.PERIODS}
    found = {p["id"]: data.Hospital(
        id=p["id"], name=p["name"] or "Unnamed hospital", lat=p["lat"], lon=p["lon"],
        phone=p["phone"], caps=dict(unknown), source="OpenStreetMap")
        for p in places if p["kind"] == "hospital"}
    for row in checked:
        if row.lat is None or row.lon is None:
            if row.id not in found:
                continue
            row.lat, row.lon = found[row.id].lat, found[row.id].lon
        if spot(spot_id(row.lat, row.lon)) is None:
            continue
        row.phone = row.phone or (found[row.id].phone if row.id in found else "")
        found[row.id] = row
    return list(found.values())


class AreaControl(incidents.Control):
    def __init__(self, places, checked, cfg, ambulances, state=None, districts=(),
                 named_roads=(), router=None, **options):
        self.places, self.districts, self.named_roads = places, districts, named_roads
        self.router = router or routing.Router()
        self.flags = {p["id"]: p["flags"] for p in places if p["kind"] == "hospital"}
        hospitals = _hospitals(places, checked)
        self.by_id = {h.id: h for h in hospitals}
        points = {h.id: (h.lat, h.lon) for h in hospitals}
        points.update({a.id: (a.lat, a.lon) for a in ambulances})
        super().__init__(hospitals, Estimates(points, self.router), cfg, (), ambulances,
                         state=state, **options)

    def usable_hospitals(self):
        return [h for h in self.by_id.values() if not NO_USE & set(self.flags.get(h.id, ()))]

    def prefetch(self, lat, lon):
        """Ask for road times before the lock is taken, so a slow network holds nobody up."""
        def near(items, count):
            return sorted(items, key=lambda i: travel.haversine_km(lat, lon, i.lat, i.lon))[:count]

        hospitals = self.usable_hospitals()
        major = [h for h in hospitals if "major" in self.flags.get(h.id, ())]
        wanted = near(hospitals, 12) + near(major, 4) + near(self.ambulances, 8)
        self.router.prefetch((lat, lon), [(w.id, w.lat, w.lon) for w in wanted])

    def _prefetch_for(self, iid):
        with self.lock:
            incident = self.incidents.get(iid)
            here = spot(incident["place_id"]) if incident else None
        if here:
            self.prefetch(*here)

    def answer(self, iid, answers):
        self._prefetch_for(iid)
        return super().answer(iid, answers)

    def reply(self, iid, hospital_id, accept, why=None):
        if not accept:
            self._prefetch_for(iid)
        return super().reply(iid, hospital_id, accept, why)

    def record_check(self, row):
        """A phone check replaces what was known about that hospital, refusals included."""
        with self.lock:
            self.by_id[row.id] = row
            self.base = [row if h.id == row.id else h for h in self.base]
            self.updates = [u for u in self.updates if u["hospital_id"] != row.id]
            self._save()

    def suggest(self, lat, lon, category):
        """What the rule would say for a crash here, without opening an incident."""
        trial = {"place_id": spot_id(lat, lon), "category": category, "period": self.period(),
                 "refused": [], "events": [], "status": "confirmed", "asking": None}
        if spot(trial["place_id"]) is None:
            return None
        with self.lock:
            self._choose(trial)
        door = trial["asking"]
        return {**door, "reason": trial["reason"]} if door else None

    def _index(self, sites):
        return Spots(self.places)

    def _belongs(self, incident):
        doors = [incident[k] for k in ("asking", "nearest", "then") if incident[k]]
        return incident["place_id"] in self.sites and all(d["id"] in self.by_id for d in doors)

    def report_at(self, source, lat, lon, detail=None, name=None, report=None,
                  choose_now=False):
        """A new incident, or one more report of a crash already known.

        choose_now asks a hospital before any question is answered (the SOS button).
        """
        place_id = spot_id(lat, lon)
        if spot(place_id) is None:
            raise incidents.IncidentError("that spot is not in Tamil Nadu")
        if source not in incidents.SOURCES:
            raise incidents.IncidentError(f"unknown alert source '{source}'")
        self.prefetch(*spot(place_id))
        with self.lock:
            entry = {"t": self.clock(), "source": source, **(report or {})}
            known = self._same_crash(lat, lon)
            if known:
                stored = self.incidents[known]
                self._merge(stored, entry, detail)
            else:
                lat, lon = spot(place_id)
                extra = {"lat": lat, "lon": lon, "reports": [entry],
                         "district": region.district_of(self.districts, lat, lon),
                         "road": region.road_at(self.named_roads, lat, lon)}
                stored = self.incidents[self.report(source, place_id, detail, name, extra)["id"]]
            if choose_now and stored["status"] == "confirmed":
                stored["category"], stored["period"] = "unsure", self.period()
                self._choose(stored)
            done = self._done(stored)
            done["merged"] = bool(known)
            return done

    def _same_crash(self, lat, lon):
        now = self.clock()
        near = [(travel.haversine_km(lat, lon, i["lat"], i["lon"]), i["id"])
                for i in self.incidents.values()
                if i["status"] in incidents.OPEN and "lat" in i
                and now - i["events"][0]["t"] <= MERGE_SECONDS]
        near = [pair for pair in near if pair[0] * 1000 <= MERGE_METRES]
        return min(near)[1] if near else None

    def _merge(self, incident, entry, detail):
        incident.setdefault("reports", []).append(entry)
        incident["detail"].update(detail or {})
        self._log(incident, "also_reported", incidents.SOURCES[entry["source"]])
        incident["priority"] = incidents.priority(incident)
        if incident["status"] == "alert" and entry["source"] not in incidents.NEEDS_CONFIRMING:
            incident["status"] = "confirmed"
            self._log(incident, "confirmed", "by a second source")
            self._send_ambulance(incident)
        else:
            self._upgrade(incident)

    def reject(self, iid):
        """The control room sets aside a false alarm or a false report."""
        with self.lock:
            incident = self._get(iid, *incidents.OPEN)
            incident["status"] = "rejected"
            self._log(incident, "rejected", "false alarm, by the operator")
            return self._done(incident)

    # -- what the control room and the desk decide by hand -------------------

    def merge(self, iid, other_id):
        """The operator says two incidents are one crash: the second folds into the first."""
        with self.lock:
            if iid == other_id:
                raise incidents.IncidentError("those are the same incident")
            kept = self._get(iid, *incidents.OPEN)
            other = self._get(other_id, *incidents.OPEN)
            kept["reports"] = sorted([*kept.get("reports", []), *other.get("reports", [])],
                                     key=lambda r: r["t"])
            # The other clip is stored under the other number, so it stays there.
            kept["detail"] = {**{k: v for k, v in other["detail"].items() if k != "clip"},
                              **kept["detail"]}
            kept.setdefault("tokens", []).extend(other.get("tokens", []))  # both can follow it
            kept["refused"] += [r for r in other["refused"] if r not in kept["refused"]]
            if not kept["asking"] and other["asking"]:
                for key in ("category", "period", "answers", "asking", "nearest", "then",
                            "backup", "reason", "status"):
                    kept[key] = other.get(key)
            other["status"], other["merged_into"] = "rejected", iid
            kept.setdefault("merged_from", []).append(other_id)
            self._log(other, "merged", f"into {iid}")
            self._log(kept, "merged", f"{other_id} folded in")
            if kept["status"] == "alert" and any(
                    r["source"] not in incidents.NEEDS_CONFIRMING for r in kept["reports"]):
                kept["status"] = "confirmed"
                self._log(kept, "confirmed", "by a second source")
            kept["priority"] = incidents.priority(kept)
            if kept["status"] != "alert" and not kept["ambulance"]:
                self._send_ambulance(kept)
            self._done(other)
            return self._done(kept)

    def assign(self, iid, ambulance_id):
        """The operator sends a unit of their own choosing."""
        with self.lock:
            incident = self._get(iid, "confirmed", "asking", "accepted", "no_hospital")
            busy = {i["ambulance"]["id"] for i in self.incidents.values()
                    if i["ambulance"] and i["status"] not in incidents.CLOSED}
            unit = next((a for a in self.ambulances
                         if a.id == ambulance_id and a.id not in busy), None)
            if unit is None:
                raise incidents.IncidentError("that unit is not free")
            self._assign(incident, unit, ", chosen by the control room")
            return self._done(incident)

    def seen(self, iid, hospital_id):
        """The desk being asked says it has the request in front of it."""
        with self.lock:
            incident = self._get(iid, "asking")
            if incident["asking"]["id"] != hospital_id:
                raise incidents.IncidentError(f"{hospital_id} is not being asked about {iid}")
            if not incident["asking"].get("seen"):
                incident["asking"]["seen"] = True
                self._log(incident, "seen", incident["asking"]["name"])
            return self._done(incident)

    # -- turned away, and coming by their own vehicle -----------------------

    def turned_away(self, iid, hospital_id, why):
        """Someone at the gate was sent away. This victim moves on at once."""
        self._prefetch_for(iid)
        with self.lock:
            incident = self._get(iid, "confirmed", "asking", "accepted")
            offered = {d["id"] for d in (incident[k] for k in
                                         ("asking", "nearest", "then", "backup")) if d}
            if hospital_id not in offered:
                raise incidents.IncidentError("that hospital was not suggested for this report")
            if why not in incidents.REFUSALS:
                raise incidents.IncidentError(f"say why: {', '.join(incidents.REFUSALS)}")
            incident["turned_away"].append({
                "hospital_id": hospital_id, "name": self.by_id[hospital_id].name, "why": why,
                "reason": incidents.REFUSALS[why], "t": self.clock(), "state": "pending"})
            incident["refused"].append({"id": hospital_id, "why": incidents.REFUSALS[why]})
            incident["category"] = incident["category"] or "unsure"
            incident["period"] = incident["period"] or self.period()
            self._log(incident, "turned_away",
                      f"{self.by_id[hospital_id].name}: {incidents.REFUSALS[why]}")
            self._choose(incident)
            return self._done(incident)

    def decide(self, iid, number, confirmed):
        """The control room checks a turned-away claim before it affects anyone else."""
        with self.lock:
            incident = self._get(iid)
            claims = incident.get("turned_away", [])
            if not 0 <= number < len(claims) or claims[number]["state"] != "pending":
                raise incidents.IncidentError("nothing to decide there")
            claim = claims[number]
            claim["state"] = "confirmed" if confirmed else "dismissed"
            self._log(incident, f"claim_{claim['state']}", claim["name"])
            if confirmed:
                self._close_door(claim["hospital_id"], claim["why"], incident)
            return self._done(incident)

    def _close_door(self, hospital_id, why, incident):
        """Stop offering a hospital for this need, to everyone, until rechecked."""
        now = datetime.fromtimestamp(self.clock())
        self.updates.append({
            "hospital_id": hospital_id, "capability": why,
            "period": incident.get("period") or self.period(), "date": f"{now:%Y-%m-%d}",
            "time": f"{now:%H:%M}", "reason": incidents.REFUSALS[why],
            "incident_id": incident["id"]})
        for other in self.incidents.values():
            if (other["status"] == "asking" and other["asking"]["id"] == hospital_id
                    and other["id"] != incident["id"]):
                self._choose(other)
                if self.on_change:
                    self.on_change(dict(other))

    def coming(self, iid, vehicle):
        """The victim is on the way in someone's own vehicle: warn the hospital."""
        with self.lock:
            incident = self._get(iid, "confirmed", "asking", "accepted", "no_hospital")
            if vehicle not in incidents.VEHICLES:
                raise incidents.IncidentError(f"a vehicle is one of: {', '.join(incidents.VEHICLES)}")
            incident["coming"] = {"vehicle": vehicle, "t": self.clock()}
            self._log(incident, "coming", f"by {incidents.VEHICLES[vehicle]}")
            return self._done(incident)

    def position(self, iid, lat, lon):
        """Where the vehicle is now, so the hospital's estimate follows it."""
        here = spot_id(lat, lon)
        if spot(here) is None:
            raise incidents.IncidentError("that spot is not in Tamil Nadu")
        with self.lock:
            incident = self._get(iid, "confirmed", "asking", "accepted")
            incident["position"] = {"lat": lat, "lon": lon, "t": self.clock()}
            for key in ("asking", "then", "backup"):
                if incident.get(key):
                    incident[key]["minutes"] = round(
                        self.table.minutes(here, incident[key]["id"]), 1)
            return self._done(incident)

    # -- which hospital ----------------------------------------------------

    def _door(self, hospital_id, place_id, checked=False):
        h = self.by_id[hospital_id]
        return {"id": h.id, "name": h.name,
                "minutes": round(self.table.minutes(place_id, h.id), 1),
                "source": self.table.source(place_id, h.id),
                "checked": checked,
                "checked_on": h.checked_on.isoformat() if checked and h.checked_on else "",
                "lat": h.lat, "lon": h.lon, "phone": h.phone}

    def _refused(self, incident):
        """Refused for this victim, or closed to everyone until the desk says otherwise."""
        needed = {"head": ("ct", "neuro"), "fracture": ("ortho",)}.get(incident["category"], ())
        return ({r["id"] for r in incident["refused"]}
                | {u["hospital_id"] for u in self.updates if u["capability"] == "emergency"}), \
               {u["hospital_id"] for u in self.updates if u["capability"] in needed}

    def _checked_near(self, incident):
        refused, _ = self._refused(incident)
        here = spot(incident["place_id"])
        return any(h.id not in refused and engine.has_emergency(h, incident["period"], self.cfg)
                   and travel.haversine_km(*here, h.lat, h.lon) <= CHECKED_REACH_KM
                   for h in self.current_hospitals() if h.checked_on)

    def _choose(self, incident):
        if self._checked_near(incident):
            super()._choose(incident)
            for key in ("asking", "nearest", "then", "backup"):
                if incident.get(key):
                    incident[key] = self._door(incident[key]["id"], incident["place_id"], True)
            return
        self._choose_from_map(incident)

    def _choose_from_map(self, incident):
        refused, lacking = self._refused(incident)
        place, category = incident["place_id"], incident["category"]
        here = spot(place)
        usable = sorted(
            (h for h in self.by_id.values()
             if h.id not in refused and not NO_USE & set(self.flags.get(h.id, ()))),
            key=lambda h: (travel.haversine_km(*here, h.lat, h.lon), h.id))
        if not usable:
            incident.update(asking=None, nearest=None, then=None, backup=None,
                            status="no_hospital", reason="No hospital is left to ask. Call 108.")
            self._log(incident, "no_hospital", incident["reason"])
            return
        nearest = self._door(usable[0].id, place)
        major = next((self._door(h.id, place) for h in usable
                      if "major" in self.flags.get(h.id, ()) and h.id not in lacking), None)
        primary, then = nearest, None
        label = incidents.CATEGORY_NAMES[category]
        reason = f"{label}: the nearest hospital on the map."
        if category in BEST_FOR and major and major["id"] != nearest["id"]:
            farther = major["minutes"] - nearest["minutes"]
            if farther <= self.cfg.T_minutes:
                primary = major
                reason = (f"{label}: a medical college or district hospital, {math.ceil(farther)} "
                          f"min farther than the nearest, within the {self.cfg.T_minutes:g}-min "
                          "limit.")
            elif category == "head":
                then = major
                reason = (f"{label}: the nearest major hospital is {math.ceil(farther)} min "
                          f"farther, over the {self.cfg.T_minutes:g}-min limit. Go to the nearest "
                          f"first, then {major['name']}.")
        others = [h for h in usable[:200] if h.id != primary["id"]]
        best = next((h for h in others if "major" in self.flags.get(h.id, ())
                     and h.id not in lacking), None) if category in BEST_FOR else None
        backup = self._door((best or others[0]).id, place) if others else None
        incident.update(asking=primary, nearest=nearest, then=then, backup=backup, status="asking",
                        reason=f"{reason} Not checked by phone: call ahead.")
        self._log(incident, "asked", f"{primary['name']}, {round(primary['minutes'])} min")

    def redirect(self, iid, hospital_id):
        """The control room asks a hospital of its own choosing."""
        with self.lock:
            incident = self._get(iid, "confirmed", "asking", "accepted", "no_hospital")
            refused = {r["id"] for r in incident["refused"]}
            if hospital_id not in self.by_id or hospital_id in refused:
                raise incidents.IncidentError(f"no hospital '{hospital_id}' to ask about {iid}")
            incident["category"] = incident["category"] or "unsure"
            incident["period"] = incident["period"] or self.period()
            door = self._door(hospital_id, incident["place_id"])
            incident.update(asking=door, then=None, status="asking",
                            reason="Chosen by the control room.")
            self._log(incident, "asked", f"{door['name']}, by the control room")
            return self._done(incident)
