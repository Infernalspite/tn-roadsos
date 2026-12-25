"""One victim, one timeline: where, what, which, ambulance, tell, log.

A person confirms every camera alert. The destination comes from engine.recommend
on the capability table, leaving out hospitals that have refused this victim.
"""
import copy
import csv
import io
import json
import threading
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from firstdoor import data, engine

SOURCES = {"camera": "Junction camera", "highway_camera": "Highway camera system",
           "bystander": "Person at the scene", "112": "112 caller"}
NEEDS_CONFIRMING = ("camera", "highway_camera")
QUESTIONS = ("breathing", "head", "bone")
ANSWERS = ("yes", "no", "unsure")
CATEGORY_NAMES = {"airway_bleeding": "Breathing or bleeding", "head": "Head injury",
                  "fracture": "Broken bone", "unsure": "Not sure"}
REFUSALS = {"ct": "CT not working", "neuro": "No neurosurgeon now",
            "ortho": "No orthopaedic surgeon now", "emergency": "Emergency closed or full"}
VEHICLES = {"auto": "auto-rickshaw", "car": "car or taxi", "bike": "two-wheeler",
            "other": "another vehicle"}
ALS_EXTRA_MINUTES = 5  # assumption: life support is worth this much longer a wait
CLOSED = ("rejected", "arrived")
OPEN = ("alert", "confirmed", "asking", "accepted", "no_hospital")
MAX_RECORDINGS = 5  # per incident, so one phone cannot fill the disk
UPDATE_COLUMNS = ["hospital_id", "capability", "period", "date", "time", "reason", "incident_id"]
TIMELINE_COLUMNS = ["incident_id", "source", "place", "event", "since_start_s", "step_s", "note"]


class IncidentError(Exception):
    """A request that does not fit the incident."""


def _cell(text):
    """Stop a spreadsheet reading a name from a public map as a formula."""
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def category_of(answers):
    """The three answers as a destination category. Doubt never bypasses a hospital."""
    breathing, head, bone = (answers.get(q, "unsure") for q in QUESTIONS)
    if breathing == "yes":
        return "airway_bleeding"
    if breathing != "no":
        return "unsure"
    if head == "yes":
        return "head"
    if head != "no":
        return "unsure"
    return "fracture" if bone == "yes" else "unsure"


def sources_of(incident):
    """The kinds of source that have reported it, first one first."""
    return list(dict.fromkeys([incident["source"],
                               *(r["source"] for r in incident.get("reports", []))]))


def priority(incident):
    answers = incident.get("answers") or {}
    hurt = max([r.get("injured") or 0 for r in incident.get("reports", [])], default=0)
    if (incident.get("category") in ("airway_bleeding", "head") or hurt >= 3
            or incident["detail"].get("person_down")
            or "yes" in (answers.get("breathing"), answers.get("head"))):
        return "high"
    if all(answers.get(q) == "no" for q in QUESTIONS) and hurt <= 1:
        return "low"
    return "medium"


def apply_updates(hospitals, updates):
    """The capability table with refusals on top. A later phone check replaces them."""
    result = []
    for h in hospitals:
        caps = None
        for u in updates:
            if u["hospital_id"] != h.id:
                continue
            said_on = data.parse_date(u["date"], "updates.csv")
            if h.checked_on and h.checked_on > said_on:
                continue
            caps = caps or dict(h.caps)
            # A broken scanner is broken day and night; staffing is only known for now.
            for period in data.PERIODS if u["capability"] == "ct" else (u["period"],):
                caps[f"{u['capability']}_{period}"] = "no"
        result.append(h if caps is None else replace(h, caps=caps))
    return result


def explain(rec, hospitals, cfg):
    """Why this door, in one or two sentences."""
    by_id = {h.id: h for h in hospitals}
    chosen = by_id[rec.primary.id]
    label = CATEGORY_NAMES[rec.category]
    farther = round(rec.primary.minutes - rec.nearest.minutes)
    if rec.category == "head":
        if engine.has_head(chosen, rec.period, cfg):
            if rec.primary.id == rec.nearest.id:
                return (f"{label}: the nearest checked emergency also has CT and a "
                        "neurosurgeon on call.")
            return (f"{label}: CT and a neurosurgeon on call. It is {farther} min farther than "
                    f"the nearest emergency, within the {cfg.T_minutes:g}-min limit.")
        if rec.next_door:
            beyond = round(rec.next_door.minutes - rec.nearest.minutes)
            return (f"{label}: the nearest neurosurgeon is {beyond} min farther, over the "
                    f"{cfg.T_minutes:g}-min limit. Go to the nearest emergency first, then "
                    f"{by_id[rec.next_door.id].name}.")
        return f"{label}: no hospital has a checked CT and neurosurgeon now. Nearest emergency."
    if rec.category == "fracture":
        if engine.has_ortho(chosen, rec.period, cfg):
            return f"{label}: the nearest checked emergency with orthopaedics."
        return f"{label}: no checked orthopaedics now. Nearest emergency."
    return f"{label}: the nearest checked emergency. It is never bypassed."


class Control:
    """Every incident in one area, the simulated fleet and the hospitals' refusals."""

    def __init__(self, hospitals, table, cfg, sites, ambulances=(), state=None, clock=time.time,
                 on_change=None):
        self.on_change = on_change
        self.base = list(hospitals)
        self.table, self.cfg, self.clock = table, cfg, clock
        self.sites = self._index(sites)
        self.ambulances = list(ambulances)
        self.state = Path(state) if state else None
        self.incidents, self.updates, self._last = {}, [], 0
        self.lock = threading.RLock()
        self._load()

    def _index(self, sites):
        return {s.id: s for s in sites}

    # -- where -------------------------------------------------------------

    def report(self, source, place_id, detail=None, name=None, extra=None):
        with self.lock:
            if source not in SOURCES:
                raise IncidentError(f"unknown alert source '{source}'")
            if place_id not in self.sites:
                raise IncidentError(f"unknown place '{place_id}'")
            incident = {
                "id": f"I{self._last + 1:03d}", "source": source,
                "place_id": place_id, "place": name or self.sites[place_id].name,
                "detail": detail or {},
                "status": "alert" if source in NEEDS_CONFIRMING else "confirmed",
                "answers": None, "category": None, "period": None, "ambulance": None,
                "asking": None, "nearest": None, "then": None, "reason": "",
                "refused": [], "events": [], "backup": None, "turned_away": [], "coming": None,
                "reports": [{"t": self.clock(), "source": source}], **(extra or {}),
            }
            incident["priority"] = priority(incident)
            self.incidents[incident["id"]] = incident
            self._last += 1
            self._log(incident, "reported", SOURCES[source])
            if incident["status"] == "confirmed":
                self._send_ambulance(incident)
            return self._done(incident)

    def note(self, iid, detail):
        """Add what was seen to an incident, such as its clip."""
        with self.lock:
            incident = self._get(iid)
            incident["detail"].update(detail)
            return self._done(incident)

    def add_media(self, iid, kind, suffix):
        """A recording from the scene. The last entry names the file the caller must write."""
        with self.lock:
            incident = self._get(iid, *OPEN)
            media = incident.setdefault("media", [])
            if len(media) >= MAX_RECORDINGS:
                raise IncidentError(f"{iid} already has {MAX_RECORDINGS} recordings")
            media.append({"kind": kind, "file": f"{len(media) + 1}.{suffix}"})
            self._log(incident, "recording", f"{kind} from the scene")
            return self._done(incident)

    def confirm(self, iid):
        with self.lock:
            incident = self._get(iid, "alert")
            incident["status"] = "confirmed"
            self._log(incident, "confirmed", "by the operator")
            self._send_ambulance(incident)
            return self._done(incident)

    def reject(self, iid):
        with self.lock:
            incident = self._get(iid, "alert")
            incident["status"] = "rejected"
            self._log(incident, "rejected", "false alarm, by the operator")
            return self._done(incident)

    def _send_ambulance(self, incident):
        busy = {i["ambulance"]["id"] for i in self.incidents.values()
                if i["ambulance"] and i["status"] not in CLOSED}
        free = [a for a in self.ambulances if a.id not in busy]
        if not free:
            self._log(incident, "ambulance", "no free ambulance: call 112")
            return
        place = incident["place_id"]
        unit = min(free, key=lambda a: (self.table.minutes(a.id, place), a.id))
        if priority(incident) == "high":
            support = self._life_support(free, place, self.table.minutes(unit.id, place))
            unit = support or unit
        self._assign(incident, unit)

    def _life_support(self, free, place, nearest_minutes):
        """The closest life-support unit, if it is not much farther than the closest unit."""
        units = [a for a in free if a.kind == "ALS"]
        if not units:
            return None
        best = min(units, key=lambda a: (self.table.minutes(a.id, place), a.id))
        near = self.table.minutes(best.id, place) - nearest_minutes <= ALS_EXTRA_MINUTES
        return best if near else None

    def _assign(self, incident, unit, note=""):
        place = incident["place_id"]
        minutes = self.table.minutes(unit.id, place)
        incident["ambulance"] = {"id": unit.id, "name": unit.name, "minutes": round(minutes, 1),
                                 "source": self.table.source(unit.id, place), "kind": unit.kind,
                                 "sent": self.clock(), "lat": unit.lat, "lon": unit.lon}
        self._log(incident, "ambulance",
                  f"{unit.name}, {round(minutes)} min away (simulated fleet){note}")

    def _upgrade(self, incident):
        """Send life support instead, once the case is known to be serious."""
        current = incident.get("ambulance")
        if not current or current.get("kind") == "ALS" or priority(incident) != "high":
            return
        busy = {i["ambulance"]["id"] for i in self.incidents.values()
                if i["ambulance"] and i["status"] not in CLOSED}
        free = [a for a in self.ambulances if a.id not in busy]
        unit = self._life_support(free, incident["place_id"], current["minutes"])
        if unit:
            self._assign(incident, unit, ", life support instead")

    # -- what and which ----------------------------------------------------

    def answer(self, iid, answers):
        with self.lock:
            incident = self._get(iid, "confirmed", "asking", "no_hospital")
            clean = {q: answers.get(q, "unsure") for q in QUESTIONS}
            if any(value not in ANSWERS for value in clean.values()):
                raise IncidentError("each answer is yes, no or unsure")
            incident["answers"] = clean
            incident["category"] = category_of(clean)
            incident["period"] = self.period()
            self._log(incident, "questions", CATEGORY_NAMES[incident["category"]])
            incident["priority"] = priority(incident)
            self._upgrade(incident)
            self._choose(incident)
            return self._done(incident)

    def _choose(self, incident):
        refused = {r["id"] for r in incident["refused"]}
        hospitals = [h for h in self.current_hospitals() if h.id not in refused]
        rec = engine.recommend(incident["place_id"], incident["category"], incident["period"],
                               hospitals, self.table, self.cfg)
        by_id = {h.id: h for h in hospitals}

        def door(option):
            if option is None:
                return None
            h = by_id[option.id]
            return {"id": h.id, "name": h.name, "minutes": round(option.minutes, 1),
                    "source": option.source,
                    "checked_on": h.checked_on.isoformat() if h.checked_on else ""}

        incident["asking"], incident["backup"] = door(rec.primary), door(rec.backup)
        incident["nearest"], incident["then"] = door(rec.nearest), door(rec.next_door)
        if rec.primary is None:
            incident["status"] = "no_hospital"
            incident["reason"] = "No checked hospital is left to ask. Call 112."
            self._log(incident, "no_hospital", incident["reason"])
            return
        incident["status"] = "asking"
        incident["reason"] = explain(rec, hospitals, self.cfg)
        self._log(incident, "asked",
                  f"{by_id[rec.primary.id].name}, {round(rec.primary.minutes)} min")

    # -- tell --------------------------------------------------------------

    def reply(self, iid, hospital_id, accept, why=None):
        with self.lock:
            incident = self._get(iid, "asking")
            asked = incident["asking"]
            if asked["id"] != hospital_id:
                raise IncidentError(f"{hospital_id} is not being asked about {iid}")
            if accept:
                incident["status"] = "accepted"
                self._log(incident, "accepted", asked["name"])
                return self._done(incident)
            if why not in REFUSALS:
                raise IncidentError(f"a refusal needs one of: {', '.join(REFUSALS)}")
            incident["refused"].append({"id": hospital_id, "why": REFUSALS[why]})
            now = datetime.fromtimestamp(self.clock())
            self.updates.append({
                "hospital_id": hospital_id, "capability": why, "period": incident["period"],
                "date": f"{now:%Y-%m-%d}", "time": f"{now:%H:%M}", "reason": REFUSALS[why],
                "incident_id": iid,
            })
            self._log(incident, "cannot_take", f"{asked['name']}: {REFUSALS[why]}")
            self._choose(incident)
            return self._done(incident)

    def arrived(self, iid):
        with self.lock:
            incident = self._get(iid, "accepted")
            incident["status"] = "arrived"
            self._log(incident, "arrived", incident["asking"]["name"])
            return self._done(incident)

    def restore(self, hospital_id):
        """Drop a hospital's refusals, after the desk says it can take patients again."""
        with self.lock:
            self.updates = [u for u in self.updates if u["hospital_id"] != hospital_id]
            self._save()

    def reset(self):
        """Forget every practice incident and refusal."""
        with self.lock:
            self.incidents, self.updates, self._last = {}, [], 0
            self._save()

    # -- reading -----------------------------------------------------------

    def current_hospitals(self):
        with self.lock:
            return apply_updates(self.base, self.updates)

    def view(self, iid):
        with self.lock:
            return copy.deepcopy(self._get(iid))

    def all(self):
        """Newest first."""
        with self.lock:
            return copy.deepcopy(list(self.incidents.values())[::-1])

    def timeline_csv(self):
        with self.lock:
            out = io.StringIO()
            writer = csv.writer(out, lineterminator="\n")
            writer.writerow(TIMELINE_COLUMNS)
            for i in self.incidents.values():
                writer.writerows([i["id"], i["source"], _cell(i["place"]), e["what"],
                                  e["since_start"], e["step"], _cell(e["note"])]
                                 for e in i["events"])
            return out.getvalue()

    # -- inside ------------------------------------------------------------

    def _belongs(self, incident):
        """False for one saved from other data: a place or hospital we do not have."""
        known = {h.id for h in self.base}
        doors = [incident[k] for k in ("asking", "nearest", "then") if incident[k]]
        return incident["place_id"] in self.sites and all(d["id"] in known for d in doors)

    def period(self):
        return data.period_of(f"{datetime.fromtimestamp(self.clock()):%H:%M}")

    def _get(self, iid, *statuses):
        incident = self.incidents.get(iid)
        if incident is None:
            raise IncidentError(f"no incident '{iid}'")
        if statuses and incident["status"] not in statuses:
            raise IncidentError(f"{iid} is '{incident['status']}', so this cannot be done now")
        return incident

    def _log(self, incident, what, note=""):
        now, events = self.clock(), incident["events"]
        events.append({
            "t": now, "what": what, "note": note,
            "since_start": round(now - events[0]["t"]) if events else 0,
            "step": round(now - events[-1]["t"]) if events else 0,
        })

    def _done(self, incident):
        self._save()
        if self.on_change:
            self.on_change(copy.deepcopy(incident))
        return copy.deepcopy(incident)

    def _save(self):
        if not self.state:
            return
        self.state.mkdir(parents=True, exist_ok=True)
        fresh = self.state / "incidents.json.tmp"
        fresh.write_text(json.dumps(list(self.incidents.values()), indent=1), encoding="utf-8")
        fresh.replace(self.state / "incidents.json")
        data.write_rows(self.state / "updates.csv", UPDATE_COLUMNS, self.updates)
        (self.state / "timeline.csv").write_text(self.timeline_csv(), encoding="utf-8")

    def _load(self):
        if not self.state:
            return
        path = self.state / "incidents.json"
        if path.exists():
            try:
                stored = json.loads(path.read_text(encoding="utf-8"))
                # Numbers are never reused, even for the ones left out below.
                self._last = max((int(i["id"][1:]) for i in stored), default=0)
                self.incidents = {i["id"]: i for i in stored if self._belongs(i)}
            except (ValueError, KeyError, TypeError):
                raise data.DataError(f"{path} is damaged. Delete it and start again.")
        self.updates = data.read_rows(self.state / "updates.csv", UPDATE_COLUMNS[:4])
