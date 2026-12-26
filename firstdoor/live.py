"""The server: public pages for anyone, the control room and hospital desks behind a login.

Served to this computer only, unless started with --lan for phones on the same hotspot.
It speaks plain http, so never expose it to the internet: put it behind HTTPS first.
"""
import gzip
import ipaddress
import json
import math
import random
import re
import secrets
import shutil
import tempfile
import threading
import time
from datetime import date
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

from firstdoor import (analytics, area, auth, cards, checks, data, engine, helper, incidents,
                       region, store as storage, travel, understand)

PUBLIC_PAGES = {"/": "citizen.html", "/login": "login.html", "/drill": "drill.html"}
STAFF_PAGES = {"/control": "control.html"}
DESK_PAGES = {"/hospital": "hospital.html"}
ASSETS = {f"/app/{name}": name for name in ("common.js", "common.css", "map.js", "charts.js", "icon.svg")}
ASSETS.update({"/sw.js": "sw.js", "/manifest.webmanifest": "manifest.webmanifest"})
JSON_TYPE = "application/json; charset=utf-8"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".jpg": "image/jpeg", ".svg": "image/svg+xml", ".webm": "video/webm",
         ".webmanifest": "application/manifest+json", ".csv": "text/csv; charset=utf-8"}
MAX_BODY = 10_000
MAX_QUESTION = 500  # characters typed into the chat or the report box
MAX_NOTE = 300
MAX_MEDIA = 60_000_000  # bytes: about half a minute of phone video
# What phones record, by content type -> file ending.
MEDIA_TYPES = {
    "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp",
    "video/mp4": "mp4", "video/quicktime": "mov", "video/webm": "webm", "video/3gpp": "3gp",
    "audio/mpeg": "mp3", "audio/mp4": "m4a", "audio/x-m4a": "m4a", "audio/aac": "aac",
    "audio/ogg": "ogg", "audio/webm": "weba", "audio/wav": "wav", "audio/x-wav": "wav",
    "audio/amr": "amr", "audio/3gpp": "3ga",
}
# File ending -> type sent back. Browsers play an iPhone's .mov only when told it is MP4.
MEDIA_SERVED = {**{end: kind for kind, end in MEDIA_TYPES.items()}, "mov": "video/mp4",
                "m4a": "audio/mp4", "wav": "audio/wav"}
LOCAL_NAMES = ("localhost", "127.0.0.1", "::1")
# What one phone may send: (how many, in how many seconds).
LIMITS = {"report": (6, 600), "media": (10, 600), "ask": (60, 60), "drill": (40, 60),
          "claim": (6, 600)}


class Refused(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class Reply(tuple):
    """(status, content type, bytes), with any extra headers beside it."""
    headers = {}


def _reply(status, kind, content, headers=None):
    made = Reply((status, kind, content))
    made.headers = headers or {}
    return made


def _json(status, value, headers=None):
    return _reply(status, JSON_TYPE, json.dumps(value, ensure_ascii=False).encode("utf-8"),
                  headers)


def _file(path):
    path = Path(path)
    if not path.is_file():
        raise Refused(404, "not found")
    return _reply(200, TYPES[path.suffix], path.read_bytes())


def _text(payload, name, limit=200):
    value = payload[name]
    if not isinstance(value, str):
        raise ValueError(f"'{name}' must be text")
    if len(value) > limit:
        raise ValueError("keep it short")
    return value


def _number(payload, name):
    value = payload[name]
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"'{name}' must be a number")
    return float(value)


def _count(payload, name, most=99):
    value = payload.get(name)
    if value in (None, ""):
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= most:
        raise ValueError(f"'{name}' must be a whole number up to {most}")
    return value


def _flag(payload, name):
    value = payload[name]
    if not isinstance(value, bool):
        raise ValueError(f"'{name}' must be true or false")
    return value


def _observations(payload):
    """What a reporter adds: how many are hurt, the vehicles and a short note."""
    found = {}
    injured = _count(payload, "injured")
    if injured is not None:
        found["injured"] = injured
    for name in ("vehicles", "note"):
        if payload.get(name):
            found[name] = _text(payload, name, MAX_NOTE).strip()
    return found


def load_languages(root):
    """Code -> strings, for every file in strings/."""
    return {path.stem: cards.load_strings(root, path.stem)
            for path in sorted((Path(root) / "strings").glob("*.json"))}


def _along(line, fraction):
    """The point that far along a [[lon, lat], ...] line, as (lat, lon)."""
    lengths = [travel.haversine_km(a[1], a[0], b[1], b[0]) for a, b in zip(line, line[1:])]
    left = sum(lengths) * min(max(fraction, 0), 1)
    for (a, b), length in zip(zip(line, line[1:]), lengths):
        if left <= length and length:
            share = left / length
            return (round(a[1] + (b[1] - a[1]) * share, 5), round(a[0] + (b[0] - a[0]) * share, 5))
        left -= length
    return (line[-1][1], line[-1][0])


class App:
    def __init__(self, root, shapes, checked, cfg, ambulances, cameras, state, lan=False,
                 feeds=None, store=None, router=None, rng=None, clock=time.time, web=None):
        self.root, self.region, self.cfg, self.clock = Path(root), shapes, cfg, clock
        self.state, self.lan, self.feeds = Path(state), lan, feeds
        self.web = Path(web) if web else None  # the built single-page app, if there is one
        self.cameras, self.ambulances = cameras, ambulances
        self.store = store or storage.Store(self.state / "roadsos.db")
        self.auth = auth.Auth(self.store, clock)
        for place in shapes.places:
            place["district"] = region.district_of(shapes.districts, place["lat"], place["lon"])
        latest = checks.rows(self.store, shapes.places)
        typed = {row.id for row in latest}
        self.control = area.AreaControl(
            shapes.places, [*(h for h in checked if h.id not in typed), *latest], cfg, ambulances,
            state=self.state, districts=shapes.districts, named_roads=shapes.named_roads,
            router=router, clock=clock, on_change=self.store.save_incident)
        self.store.replace_places(shapes.places)
        self.store.replace_fleet(ambulances, cameras)
        for incident in self.control.all():
            self.store.save_incident(incident)
        self.languages = load_languages(root)
        towns = [p for p in shapes.places if p["kind"] == "town"]
        names = [{**p, "rank": 1} for p in towns]
        names += [{**p, "rank": 2 if p.get("kind") != "village" else 3} for p in shapes.localities]
        names += [{**p, "rank": 2} for p in shapes.places
                  if p["kind"] in ("hospital", "police") and p["name"]]
        self.index = understand.PlaceIndex(names)
        self.towns = [(p["lat"], p["lon"], p["name"]) for p in towns]
        self.drill = analytics.Drill(self.control, towns, rng or random.Random())
        self.used, self.used_lock = {}, threading.Lock()
        self.practice = self._load_practice()

    # -- requests ------------------------------------------------------------

    def handle(self, method, target, headers, body):
        """(status, content type, bytes). Header names are lower-case."""
        try:
            host = headers.get("host", "")
            if not self._local(host):
                raise Refused(403, "open this as localhost or 127.0.0.1")
            parts = urlsplit(target)
            path = parts.path
            query = {k: v[0] for k, v in parse_qs(parts.query).items()}
            user = self._user(headers)
            client = headers.get("x-client", "")
            if method == "GET":
                return self._get(path, query, user, client)
            if method != "POST":
                raise Refused(405, "only GET and POST")
            if headers.get("origin") not in (None, f"http://{host}"):
                raise Refused(403, "another website may not press these buttons")
            content_type = headers.get("content-type", "").split(";")[0].strip().lower()
            upload = re.fullmatch(r"/api/media/(I\d+)", path)
            if upload:
                self._limit(client, "media", user)
                return _json(200, self._recording(upload.group(1), content_type, body, query,
                                                  user))
            if content_type != "application/json":
                raise Refused(415, "send JSON")
            payload = json.loads(body or b"{}")
            if not isinstance(payload, dict):
                raise ValueError("send a JSON object")
            if path == "/api/login":
                return self._login(payload, client)
            if path == "/api/logout":
                self.auth.logout(self._token(headers))
                return _json(200, {"ok": True}, {"Set-Cookie": self._cookie("", 0)})
            return _json(200, self._post(path, payload, user, client))
        except Refused as err:
            return _json(err.status, {"error": str(err)})
        except KeyError as err:
            return _json(400, {"error": f"missing {err}"})
        except (incidents.IncidentError, data.DataError, auth.AuthError, analytics.DrillError,
                ValueError) as err:
            return _json(400, {"error": str(err)})

    def _local(self, host):
        name = urlsplit(f"//{host}").hostname or ""
        if name in LOCAL_NAMES:
            return True
        if not self.lan:
            return False
        try:  # an address cannot be re-pointed by someone else's DNS, a name can
            ipaddress.ip_address(name)
        except ValueError:
            return False
        return True

    # -- who is asking -------------------------------------------------------

    def _token(self, headers):
        try:
            jar = SimpleCookie(headers.get("cookie", ""))
        except CookieError:
            return ""
        return jar["session"].value if "session" in jar else ""

    def _user(self, headers):
        token = self._token(headers)
        return self.auth.session(token) if token else None

    def _cookie(self, token, age=auth.SESSION_SECONDS):
        return f"session={token}; Path=/; Max-Age={age}; HttpOnly; SameSite=Strict"

    def _login(self, payload, client):
        name = _text(payload, "username", 60)
        try:
            token = self.auth.login(name, _text(payload, "password"), client)
        except auth.AuthError as err:
            self.store.audit(name, "login_failed")
            raise Refused(401, str(err))
        user = self.auth.session(token)
        self.store.audit(user["username"], "login")
        return _json(200, {"user": user}, {"Set-Cookie": self._cookie(token)})

    @staticmethod
    def _need(user, roles=auth.STAFF):
        if not user:
            raise Refused(401, "sign in first")
        if user["role"] not in roles:
            raise Refused(403, "your login may not do that")
        return user

    def _limit(self, client, what, user=None):
        if user:
            return
        most, seconds = LIMITS[what]
        now = self.clock()
        with self.used_lock:
            recent = [t for t in self.used.get((client, what), []) if now - t < seconds]
            if len(recent) >= most:
                raise Refused(429, "Too many from this phone. Call 108.")
            self.used[client, what] = [*recent, now]

    def _sees(self, user, incident):
        """District controllers see their own district only."""
        return user["role"] != "district" or incident.get("district") == user["district"]

    def _staff_incident(self, user, iid):
        self._need(user)
        incident = self.control.view(iid)
        if not self._sees(user, incident):
            raise Refused(403, f"{iid} is outside your district")
        return incident

    def _own(self, iid, token):
        """The incident, for the person who reported it."""
        with self.control.lock:
            incident = self.control.incidents.get(iid)
            held = incident.get("tokens", []) if incident else []
            if not token or not any(secrets.compare_digest(token.encode(), t.encode())
                                    for t in held):
                raise Refused(403, "this is not your report")
            while incident.get("merged_into") in self.control.incidents:
                incident = self.control.incidents[incident["merged_into"]]
            return self.control.view(incident["id"])

    def _may(self, user, token, iid):
        """The reporter by their token, or staff by their login."""
        if user:
            return self._staff_incident(user, iid)
        return self._own(iid, token)

    # -- reading -------------------------------------------------------------

    def _web_file(self, path):
        """The built single-page app: its own files, and the same page for each of its screens."""
        if path.startswith("/assets/"):
            name = path[len("/assets/"):]
            if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", name):
                raise Refused(404, "not found")
            reply = _file(self.web / "assets" / name)
            # The name carries a hash of the contents, so a browser may keep it.
            reply.headers = {"Cache-Control": "public, max-age=31536000, immutable"}
            return reply
        if path in ("/sw.js", "/manifest.webmanifest", "/icon.svg"):
            return _file(self.web / path[1:])
        if "." in path.rsplit("/", 1)[-1]:
            raise Refused(404, "not found")
        return _file(self.web / "index.html")

    def _get(self, path, query, user, client):
        data_path = path.startswith(("/api/", "/clips/", "/frame/", "/media/")) \
            or path == "/timeline.csv"
        if self.web and not data_path:
            return self._web_file(path)
        if path in PUBLIC_PAGES:
            return _file(self.root / "app" / PUBLIC_PAGES[path])
        if path in STAFF_PAGES or path in DESK_PAGES:
            roles = auth.STAFF if path in STAFF_PAGES else auth.ROLES
            if not user or user["role"] not in roles:
                return _reply(303, TYPES[".html"], b"", {"Location": f"/login?next={quote(path)}"})
            return _file(self.root / "app" / {**STAFF_PAGES, **DESK_PAGES}[path])
        if path in ASSETS:
            return _file(self.root / "app" / ASSETS[path])
        public = {
            "/api/strings": lambda: self.languages,
            "/api/places": lambda: {"fetched": self.region.fetched, "places": self.region.places},
            "/api/map": lambda: {"outline": self.region.outline, "roads": self.region.roads},
            "/api/districts": lambda: [{"name": d["name"], "ta": d.get("ta", "")}
                                       for d in self.region.districts],
            "/api/me": lambda: {"user": user},
            "/api/checked": self.fresh_checks,
            "/api/overview": self.overview,
        }
        if path in public:
            return _json(200, public[path]())
        if path == "/api/where":
            found = self.index.find(query.get("q", "")[:80])
            return _json(200, {"place": found})
        if path == "/api/mine":
            incident = self._own(query.get("id", ""), query.get("token", ""))
            return _json(200, self.public_view(incident))
        if path == "/api/drill":
            self._limit(client, "drill", user)
            return _json(200, self.drill.question())
        staff = {"/api/state": self.snapshot, "/api/analytics": self.analysis,
                 "/api/callnext": self.call_next, "/api/hospitals": self.hospital_checks}
        if path in staff:
            return _json(200, staff[path](self._need(user)))
        if path == "/api/camera/stats":
            self._need(user)
            if not self.feeds:
                raise ValueError("the detector is not installed: see README, 'Camera detector'")
            return _json(200, self.feeds.counts(query.get("id", "")))
        if path == "/api/coverage":
            self._need(user)
            period = query.get("period", "day")
            if period not in data.PERIODS:
                raise ValueError("period is day or night")
            return _json(200, self.coverage(period))
        if path == "/api/audit":
            self._need(user, ("state",))
            return _json(200, self.store.audit_log())
        if path == "/api/users":
            self._need(user, ("state",))
            return _json(200, self.store.users())
        if path == "/api/desk":
            return _json(200, self.desk(self._need(user, auth.ROLES), query.get("hospital", "")))
        if path == "/timeline.csv":
            self._need(user, ("state", "dispatcher"))
            return _reply(200, TYPES[".csv"], self.control.timeline_csv().encode("utf-8"))
        found = re.fullmatch(r"/clips/(I\d+)/(\d{1,4})\.jpg", path)
        if found:
            self._media_access(user, query.get("token", ""), found.group(1))
            return _file(self.state / "clips" / found.group(1) / f"{int(found.group(2)):04d}.jpg")
        found = re.fullmatch(r"/frame/([A-Za-z0-9_-]+)\.jpg", path)
        if found:
            self._need(user)
            frame = self.feeds.frame(found.group(1)) if self.feeds else None
            if frame:
                return _reply(200, TYPES[".jpg"], frame)
        found = re.fullmatch(r"/media/(I\d+)/([1-9]\.[a-z0-9]{2,4})", path)
        if found:
            self._media_access(user, query.get("token", ""), found.group(1))
            file = self.state / "media" / found.group(1) / found.group(2)
            served = MEDIA_SERVED.get(file.suffix[1:])
            if served and file.is_file():
                return _reply(200, served, file.read_bytes())
        raise Refused(404, "not found")

    def _media_access(self, user, token, iid):
        """Faces and voices: staff, the hospital being asked, or whoever sent them."""
        if user and user["role"] == "hospital":
            asking = self.control.view(iid).get("asking") or {}
            if asking.get("id") != user["hospital_id"]:
                raise Refused(403, "that case is not coming to you")
            return
        self._may(user, token, iid)

    # -- writing -------------------------------------------------------------

    def _post(self, path, payload, user, client):
        control = self.control
        if path == "/api/report":
            return self._report(payload, user, client)
        if path == "/api/understand":
            self._limit(client, "ask", user)
            at = (_number(payload, "lat"), _number(payload, "lon")) if "lat" in payload else None
            return understand.parse(_text(payload, "text", MAX_QUESTION), self.index, at)
        if path == "/api/ask":
            self._limit(client, "ask", user)
            return self._ask(payload)
        if path == "/api/drill":
            self._limit(client, "drill", user)
            result = self.drill.grade(_text(payload, "key"), _text(payload, "chosen"))
            self.store.add_drill(result["category"], result["town"], _text(payload, "chosen"),
                                 result["correct"], result["basis"])
            return result
        if path in ("/api/answer", "/api/details", "/api/coming", "/api/position",
                    "/api/turned_away"):
            return self._from_scene(path, payload, user, client)
        if path in ("/api/reply", "/api/restore", "/api/check", "/api/seen"):
            self._need(user, auth.ROLES)
        if path == "/api/reply":
            return self._hospital_reply(payload, user)
        if path == "/api/seen":
            iid = _text(payload, "id")
            hospital = self._own_hospital(user, _text(payload, "hospital_id"))
            if user["role"] != "hospital":
                self._staff_incident(user, iid)
            self.control.seen(iid, hospital)
            self.store.audit(user["username"], "seen", f"{iid} {hospital}")
            return {"ok": True}
        if path == "/api/restore":
            hospital = self._own_hospital(user, _text(payload, "hospital_id"))
            control.restore(hospital)
            self.store.audit(user["username"], "restore", hospital)
            return {"ok": True}
        if path == "/api/check":
            return self._check(payload, user)

        self._need(user)
        if path in ("/api/confirm", "/api/reject", "/api/arrived"):
            iid = _text(payload, "id")
            self._staff_incident(user, iid)
            done = getattr(control, path.rsplit("/", 1)[1])(iid)
        elif path == "/api/redirect":
            iid = _text(payload, "id")
            self._staff_incident(user, iid)
            done = control.redirect(iid, _text(payload, "hospital_id"))
        elif path == "/api/decide":
            iid = _text(payload, "id")
            self._staff_incident(user, iid)
            done = control.decide(iid, _count(payload, "number"), _flag(payload, "confirmed"))
        elif path == "/api/merge":
            iid, other = _text(payload, "id"), _text(payload, "other")
            self._staff_incident(user, iid)
            self._staff_incident(user, other)
            done = control.merge(iid, other)
        elif path == "/api/assign":
            iid = _text(payload, "id")
            self._staff_incident(user, iid)
            done = control.assign(iid, _text(payload, "ambulance_id"))
        elif path == "/api/camera":
            return self._camera(payload, user)
        elif path == "/api/users":
            self._need(user, ("state",))
            self.auth.create(_text(payload, "username", 60), _text(payload, "password"),
                             _text(payload, "role"), str(payload.get("district", ""))[:60],
                             str(payload.get("hospital_id", ""))[:60])
            self.store.audit(user["username"], "add_login", payload["username"])
            return {"ok": True}
        elif path == "/api/practice":
            self._need(user, ("state",))
            return self._practise(_text(payload, "action"), user)
        elif path == "/api/reset":
            self._need(user, ("state",))
            return self._reset(user)
        else:
            raise Refused(404, "not found")
        self.store.audit(user["username"], path.rsplit("/", 1)[1], done["id"])
        return self.staff_view(done)

    def _report(self, payload, user, client):
        self._limit(client, "report", user)
        lat, lon = _number(payload, "lat"), _number(payload, "lon")
        source = "bystander"
        if user and user["role"] in auth.STAFF:
            source = payload.get("source", "112")
        detail = {"raised_by": "button"} if source in incidents.NEEDS_CONFIRMING else {}
        made = self.control.report_at(source, lat, lon, detail, report=_observations(payload),
                                      choose_now=True)
        token = secrets.token_urlsafe(18)
        with self.control.lock:
            stored = self.control.incidents[made["id"]]
            stored.setdefault("tokens", []).append(token)
            self.control._save()
        if user:
            self.store.audit(user["username"], "report", made["id"])
        return {"incident": {**self.public_view(made), "merged": made["merged"]}, "token": token}

    def _from_scene(self, path, payload, user, client):
        iid = _text(payload, "id")
        self._may(user, str(payload.get("token", "")), iid)
        control = self.control
        if path == "/api/answer":
            answers = payload["answers"]
            if not isinstance(answers, dict):
                raise ValueError("'answers' must be an object")
            done = control.answer(iid, answers)
        elif path == "/api/details":
            seen = _observations(payload)
            with control.lock:
                control.incidents[iid].setdefault("reports", []).append(
                    {"t": self.clock(), "source": "bystander", **seen})
                control.incidents[iid]["priority"] = incidents.priority(control.incidents[iid])
                control._upgrade(control.incidents[iid])
                done = control._done(control.incidents[iid])
        elif path == "/api/coming":
            done = control.coming(iid, _text(payload, "vehicle"))
        elif path == "/api/position":
            done = control.position(iid, _number(payload, "lat"), _number(payload, "lon"))
        else:
            self._limit(client, "claim", user)
            done = control.turned_away(iid, _text(payload, "hospital_id"), _text(payload, "why"))
        return self.staff_view(done) if user else self.public_view(done)

    def _own_hospital(self, user, hospital_id):
        """A desk acts for its own hospital only; staff may record what was said by phone."""
        self._need(user, auth.ROLES)
        if user["role"] == "hospital" and user["hospital_id"] != hospital_id:
            raise Refused(403, "that is another hospital")
        return hospital_id

    def _hospital_reply(self, payload, user):
        iid = _text(payload, "id")
        hospital = self._own_hospital(user, _text(payload, "hospital_id"))
        if user["role"] != "hospital":
            self._staff_incident(user, iid)
        accept = _flag(payload, "accept")
        done = self.control.reply(iid, hospital, accept,
                                  None if accept else _text(payload, "why"))
        self.store.audit(user["username"], "accepted" if accept else "cannot_take",
                         f"{iid} {hospital}")
        return self.staff_view(done)

    def _check(self, payload, user):
        hospital = self._own_hospital(user, _text(payload, "hospital_id"))
        place = next((p for p in self.region.places
                      if p["id"] == hospital and p["kind"] == "hospital"), None)
        if not place:
            raise ValueError(f"no hospital '{hospital}' on the map")
        given = payload["caps"]
        if not isinstance(given, dict):
            raise ValueError("'caps' must be an object")
        caps = checks.clean_caps(given)
        note = str(payload.get("note", ""))[:MAX_NOTE]
        self.store.add_check(hospital, caps, user["username"], date.fromtimestamp(
            self.clock()).isoformat() if self.cfg.as_of is None else self.cfg.as_of.isoformat(),
            note)
        self.control.record_check(checks.row(place, self.store.checks()[hospital]))
        self.store.audit(user["username"], "phone_check", hospital)
        return {"ok": True}

    def _camera(self, payload, user):
        if not self.feeds:
            raise ValueError("the detector is not installed: see README, 'Camera detector'")
        camera, action = _text(payload, "camera_id"), _text(payload, "action")
        if action == "start":
            self.feeds.start(camera)
        elif action == "stop":
            self.feeds.stop(camera)
        else:
            raise ValueError("'action' is start or stop")
        self.store.audit(user["username"], f"camera_{action}", camera)
        return {"ok": True}

    def _reset(self, user):
        if self.feeds:
            self.feeds.stop_all()
        self.control.reset()
        self.store.clear_incidents()
        for folder in ("clips", "media"):
            shutil.rmtree(self.state / folder, ignore_errors=True)
        self.store.audit(user["username"], "reset")
        return {"ok": True}

    def _recording(self, iid, content_type, body, query, user):
        """Store a photo, video or voice note and attach it to its incident."""
        suffix = MEDIA_TYPES.get(content_type)
        if not suffix:
            raise Refused(415, "send a photo, a video or a voice recording")
        if not body:
            raise ValueError("the recording is empty")
        if len(body) > MAX_MEDIA:
            raise Refused(413, "too long: record a shorter clip")
        if user and not self.control.incidents.get(iid):
            raise ValueError(f"no incident '{iid}'")
        self._may(user, query.get("token", ""), iid)  # before anything is written
        folder = self.state / "media" / iid
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as part:
            part.write(body)
        try:
            with self.control.lock:  # no screen sees the entry before the file is in place
                incident = self.control.add_media(iid, content_type.split("/")[0], suffix)
                Path(part.name).replace(folder / incident["media"][-1]["file"])
        finally:
            Path(part.name).unlink(missing_ok=True)
        return self.staff_view(incident) if user else self.public_view(incident)

    def _ask(self, payload):
        text, lang = _text(payload, "text", MAX_QUESTION), _text(payload, "lang")
        if lang not in self.languages:
            raise ValueError(f"no language '{lang}'")
        at = (_number(payload, "lat"), _number(payload, "lon")) if "lat" in payload else None
        return helper.answer(text, self.languages[lang]["helper"], at, self.region.places)

    # -- from the detector ---------------------------------------------------

    def camera_alert(self, camera_id, alert, frames, fps):
        """A possible crash seen on a camera. Nothing is sent until a person confirms."""
        camera = next(c for c in self.cameras if c.id == camera_id)
        detail = {k: alert[k] for k in ("vehicles", "two_wheeler", "person_down")}
        detail["video_seconds"] = alert["impact"]
        incident = self.control.report_at("camera", camera.lat, camera.lon, detail, camera.name)
        folder = self.state / "clips" / incident["id"]
        folder.mkdir(parents=True, exist_ok=True)
        for number, picture in enumerate(frames):
            (folder / f"{number:04d}.jpg").write_bytes(picture)
        if frames:
            self.control.note(incident["id"], {"clip": {"frames": len(frames), "fps": fps}})

    # -- what each screen shows ----------------------------------------------

    def ambulance_progress(self, incident):
        """Where the SIMULATED unit would be by now."""
        unit = incident.get("ambulance")
        if not unit or "sent" not in unit:
            return None
        scene, base = (incident["lat"], incident["lon"]), (unit["lat"], unit["lon"])
        needed = max(unit["minutes"] * 60, 1)
        gone = self.clock() - unit["sent"]
        stage, point, left = "on_way", base, max(needed - gone, 0) / 60
        accepted = next((e["t"] for e in incident["events"] if e["what"] == "accepted"), None)
        if incident["status"] == "arrived":
            door = incident["asking"]
            stage, point, left = "at_hospital", (door["lat"], door["lon"]), 0
        elif incident["status"] == "rejected":
            stage, left = "stood_down", 0
        elif gone < needed:
            point = _along(self.control.router.path(base, scene), gone / needed)
        elif incident["status"] == "accepted" and accepted and incident.get("asking"):
            door = incident["asking"]
            to_door = max(door["minutes"] * 60, 1)
            moved = self.clock() - max(accepted, unit["sent"] + needed)
            stage, left = "to_hospital", max(to_door - moved, 0) / 60
            point = _along(self.control.router.path(scene, (door["lat"], door["lon"])),
                           moved / to_door)
        else:
            stage, point = "at_scene", scene
        return {"id": unit["id"], "name": unit["name"], "kind": unit.get("kind", "BLS"),
                "stage": stage, "minutes_left": round(left, 1), "lat": point[0], "lon": point[1],
                "simulated": True}

    def fresh_checks(self):
        """hospital id -> when it was last phoned and what was said, while that check still counts.

        Public: only the yes and no answers, never who asked or what was noted."""
        today = self.cfg.as_of
        return {hid: {"on": c["checked_on"],
                      "caps": {k: v for k, v in c["caps"].items() if v != "unknown"}}
                for hid, c in self.store.checks().items()
                if (today - data.parse_date(c["checked_on"], "check")).days <= self.cfg.stale_days}

    def public_view(self, incident):
        """What the reporter may see of their own report."""
        keep = ("id", "status", "place", "district", "road", "lat", "lon", "priority", "category",
                "answers", "asking", "then", "backup", "reason", "coming")
        out = {k: incident.get(k) for k in keep}
        out["ambulance"] = self.ambulance_progress(incident)
        out["turned_away"] = [{"name": c["name"], "state": c["state"]}
                              for c in incident.get("turned_away", [])]
        out["reports"] = len(incident.get("reports", []))
        out["media"] = len(incident.get("media", []))
        out["steps"] = [{"t": e["t"], "what": e["what"]} for e in incident.get("events", [])]
        return out

    def staff_view(self, incident):
        out = {k: v for k, v in incident.items() if k != "tokens"}
        out["sources"] = incidents.sources_of(incident)
        out["progress"] = self.ambulance_progress(incident)
        door = incident.get("asking")
        if door and incident["status"] in ("asking", "accepted"):
            out["route"] = self.control.router.path((incident["lat"], incident["lon"]),
                                                    (door["lat"], door["lon"]))
            out["ranking"] = self.ranking(incident)
        return out

    def ranking(self, incident, limit=6):
        """Alternatives for the control room, with the score's parts shown."""
        here = (incident["lat"], incident["lon"])
        place = incident["place_id"]
        period = incident.get("period") or self.control.period()
        category = incident.get("category") or "unsure"
        refused = {r["id"] for r in incident.get("refused", [])}
        hospitals = {h.id: h for h in self.control.current_hospitals()}
        near = sorted((h for h in self.control.usable_hospitals() if h.id not in refused),
                      key=lambda h: travel.haversine_km(*here, h.lat, h.lon))[:25]
        asking = (incident.get("asking") or {}).get("id")
        rows = []
        for base in near:
            h = hospitals[base.id]
            minutes = self.control.table.minutes(place, h.id)
            flags = self.control.flags.get(h.id, ())
            test = {"head": engine.has_head, "fracture": engine.has_ortho}.get(
                category, engine.has_emergency)
            checked = not engine.is_stale(h, self.cfg)
            if checked and test(h, period, self.cfg):
                capability, level = 30, "checked_yes"
            elif checked:
                capability, level = 0, "checked_no"
            elif "major" in flags:
                capability, level = 20, "likely"
            else:
                capability, level = 10, "unknown"
            parts = {"time": round(max(0, 50 - minutes)), "capability": capability,
                     "receiving": 10 if h.id == asking and incident["status"] == "accepted" else 0,
                     "fresh": round(10 * max(0, 1 - (self.cfg.as_of - h.checked_on).days
                                             / self.cfg.stale_days)) if checked else 0}
            rows.append({"id": h.id, "name": h.name, "minutes": round(minutes, 1),
                         "phone": h.phone, "lat": h.lat, "lon": h.lon, "level": level,
                         "parts": parts, "score": sum(parts.values()),
                         "source": self.control.table.source(place, h.id)})
        rows.sort(key=lambda r: (-r["score"], r["minutes"], r["id"]))
        return rows[:limit]

    def overview(self):
        """Counts only, for the public front page."""
        found = [i for i in self.control.all() if not i.get("merged_into")]
        busy = {i["ambulance"]["id"] for i in found
                if i["ambulance"] and i["status"] not in incidents.CLOSED}
        return {"active": sum(i["status"] in incidents.OPEN for i in found),
                "accepted": sum(i["status"] == "accepted" for i in found), "total": len(found),
                "checked": len(self.store.checks()), "ambulances": len(self.ambulances),
                "ambulances_free": len(self.ambulances) - len(busy)}

    def snapshot(self, user):
        everything = self.control.all()
        shown = [i for i in everything if self._sees(user, i)]
        busy = {i["ambulance"]["id"] for i in everything
                if i["ambulance"] and i["status"] not in incidents.CLOSED}
        moving = {p["id"]: p for p in (self.ambulance_progress(i) for i in everything
                                       if i["status"] not in incidents.CLOSED) if p}
        refusals = {}
        for update in self.control.updates:
            refusals.setdefault(update["hospital_id"], []).append(update["reason"])
        ambulances = []
        for a in self.ambulances:
            at = moving.get(a.id)
            ambulances.append({"id": a.id, "name": a.name, "kind": a.kind,
                               "lat": at["lat"] if at else a.lat,
                               "lon": at["lon"] if at else a.lon, "busy": a.id in busy,
                               "stage": at["stage"] if at else "free"})
        return {
            "user": user, "period": self.control.period(), "T": self.cfg.T_minutes,
            "doctor_reviewed": self.cfg.doctor_reviewed, "detector": self.feeds is not None,
            "ambulances": ambulances,
            "cameras": [{"id": c.id, "name": c.name, "lat": c.lat, "lon": c.lon,
                         "video": bool(c.video),
                         "feed": self.feeds.status(c.id) if self.feeds else None}
                        for c in self.cameras],
            "incidents": [self.staff_view(i) for i in shown], "refusals": refusals,
            "refusal_reasons": incidents.REFUSALS, "vehicles": incidents.VEHICLES,
        }

    def desk(self, user, wanted):
        """One hospital's screen."""
        hospital_id = user["hospital_id"] if user["role"] == "hospital" else wanted
        incidents_now = self.control.all()
        asked = list(dict.fromkeys(i["asking"]["id"] for i in incidents_now
                                   if i.get("asking") and i["status"] in ("asking", "accepted")))
        hospitals = {h.id: h for h in self.control.current_hospitals()}
        if user["role"] != "hospital" and hospital_id not in hospitals:
            hospital_id = asked[0] if asked else ""
        h = hospitals.get(hospital_id)
        requests = []
        for i in incidents_now:
            if h and i.get("asking") and i["asking"]["id"] == hospital_id \
                    and i["status"] in ("asking", "accepted"):
                requests.append({
                    **{k: i.get(k) for k in ("id", "status", "place", "category", "priority",
                                             "coming", "position", "media", "detail")},
                    "minutes": i["asking"]["minutes"], "reports": i.get("reports", []),
                    "lat": i["lat"], "lon": i["lon"], "seen": bool(i["asking"].get("seen")),
                    "ambulance": self.ambulance_progress(i)})
        check = self.store.checks().get(hospital_id)
        return {
            "user": user,
            "hospital": h and {"id": h.id, "name": h.name, "phone": h.phone,
                               "lat": h.lat, "lon": h.lon},
            "requests": requests,
            "history": self._desk_history(h, incidents_now) if h else [],
            "waiting": [{"id": a, "name": hospitals[a].name} for a in asked
                        if a != hospital_id and user["role"] != "hospital"],
            "refused": [u["reason"] for u in self.control.updates
                        if u["hospital_id"] == hospital_id],
            "caps": dict(h.caps) if h else {},
            "checked_on": check["checked_on"] if check else "",
            "reasons": incidents.REFUSALS, "vehicles": incidents.VEHICLES,
        }

    def _desk_history(self, hospital, found):
        """Every request this hospital was sent and how it ended, newest first."""
        def when(incident, what):
            return next((e["t"] for e in reversed(incident["events"]) if e["what"] == what
                         and e["note"].startswith(hospital.name)), incident["events"][-1]["t"])

        rows = []
        for i in found:
            row = {"id": i["id"], "place": i["place"], "category": i.get("category"), "why": ""}
            rows += [{**row, "outcome": "refused", "why": r["why"], "t": when(i, "cannot_take")}
                     for r in i.get("refused", []) if r["id"] == hospital.id]
            rows += [{**row, "outcome": "turned_away", "why": c["reason"], "t": c["t"]}
                     for c in i.get("turned_away", []) if c["hospital_id"] == hospital.id]
            door = i.get("asking")
            if door and door["id"] == hospital.id and i["status"] in ("accepted", "arrived"):
                rows.append({**row, "outcome": i["status"], "t": when(i, i["status"])})
        return sorted(rows, key=lambda r: r["t"], reverse=True)[:50]

    def hospital_checks(self, user):
        latest = self.store.checks()
        return {"checks": {hid: {k: c[k] for k in ("caps", "checked_on", "checked_by", "note")}
                           for hid, c in latest.items()},
                "stale_days": self.cfg.stale_days, "today": self.cfg.as_of.isoformat()}

    def call_next(self, user):
        places = self.region.places
        if user["role"] == "district":
            places = [p for p in places if p.get("district") == user["district"]]
        recent = [i for i in self.control.all() if "lat" in i]
        return checks.call_next(places, self.store.checks(), recent, self.cfg.as_of)

    def coverage(self, period):
        """Hospitals that count for a head injury, and the towns they serve."""
        centres = []
        flags = self.control.flags
        usable = {h.id for h in self.control.usable_hospitals()}
        closed = {u["hospital_id"] for u in self.control.updates
                  if u["capability"] in ("ct", "neuro", "emergency")}
        for h in self.control.current_hospitals():
            if h.id not in usable or h.id in closed:
                continue
            if not engine.is_stale(h, self.cfg):
                if engine.has_head(h, period, self.cfg):
                    centres.append({"id": h.id, "name": h.name, "lat": h.lat, "lon": h.lon,
                                    "basis": "checked"})
            elif "major" in flags.get(h.id, ()):
                centres.append({"id": h.id, "name": h.name, "lat": h.lat, "lon": h.lon,
                                "basis": "map"})
        return {"period": period, "centres": centres, "towns": self.towns}

    def analysis(self, user):
        shown = [i for i in self.control.all()
                 if self._sees(user, i) and not i.get("merged_into")]
        answers = self.store.drill_answers()
        points = [{"lat": i["lat"], "lon": i["lon"], "t": i["events"][0]["t"],
                   "road": i.get("road", "")} for i in shown if i["status"] != "rejected"]
        practising = bool(self.practice)
        spots = analytics.hotspots(self.practice if practising else points)
        return {
            "metrics": analytics.metrics(shown), "practice": len(self.practice),
            "hotspots": [{**s, "synthetic": practising,
                          "place": region.spot_name(self.region.places, s["lat"], s["lon"])}
                         for s in spots[:12]],
            "drill": {"n": len(answers), "correct": sum(a["correct"] for a in answers),
                      "phone_checked": sum(1 for a in answers if a["basis"] == "phone")},
            "checked": len(self.store.checks()),
            "series": self._series(user, shown),
        }

    def _series(self, user, shown):
        """Recorded incidents and SYNTHETIC practice rows, each marked as what it is."""
        rows = []
        for i in shown:
            if i["status"] == "rejected":
                continue
            start = i["events"][0]["t"]
            row = {"t": start, "lat": i["lat"], "lon": i["lon"], "district": i.get("district", ""),
                   "priority": i.get("priority", ""), "source": i["source"], "synthetic": False}
            for key, what in (("accept_s", "accepted"), ("arrive_s", "arrived")):
                done = next((e["t"] for e in i["events"] if e["what"] == what), None)
                if done is not None:
                    row[key] = round(done - start)
            rows.append(row)
        rows += [{"t": p["t"], "lat": p["lat"], "lon": p["lon"], "district": p.get("district", ""),
                  "priority": "", "source": "", "synthetic": True} for p in self.practice
                 if user["role"] != "district" or p.get("district") == user["district"]]
        return rows

    # -- practice history, SYNTHETIC -----------------------------------------

    def _load_practice(self):
        path = self.state / "practice.json"
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []

    def _practise(self, action, user):
        if action == "load":
            self.practice = analytics.practice_history(self.towns, 120, random.Random(7),
                                                       self.clock())
            for row in self.practice:
                row["district"] = region.district_of(self.region.districts, row["lat"],
                                                     row["lon"])
        elif action == "clear":
            self.practice = []
        else:
            raise ValueError("'action' is load or clear")
        self.state.mkdir(parents=True, exist_ok=True)
        (self.state / "practice.json").write_text(json.dumps(self.practice), encoding="utf-8")
        self.store.audit(user["username"], f"practice_{action}")
        return {"ok": True, "rows": len(self.practice)}


def _part(wanted, content):
    """(status, bytes, extra headers) for a Range request. Safari will not play without it."""
    size = len(content)
    found = re.fullmatch(r"bytes=(\d*)-(\d*)", wanted or "")
    if not found or found.group(1) == found.group(2) == "":
        return 200, content, {"Accept-Ranges": "bytes"}
    first, last = found.groups()
    if first:
        start, end = int(first), min(int(last), size - 1) if last else size - 1
    else:
        start, end = max(size - int(last), 0), size - 1
    if start > end or start >= size:
        return 416, b"", {"Content-Range": f"bytes */{size}"}
    return 206, content[start:end + 1], {"Content-Range": f"bytes {start}-{end}/{size}",
                                         "Accept-Ranges": "bytes"}


def too_big(target, length):
    return not 0 <= length <= (MAX_MEDIA if target.startswith("/api/media/") else MAX_BODY)


def respond(app, method, target, headers, body):
    """(status, header pairs, content) as they go out, whatever server is carrying them."""
    status, kind, content = reply = app.handle(method, target, headers, body)
    extra = dict(reply.headers)
    if status == 200 and kind.startswith(("video/", "audio/")):
        status, content, ranged = _part(headers.get("range"), content)
        extra.update(ranged)
    elif (len(content) > 2000 and kind.startswith(("application/json", "text/"))
          and "gzip" in headers.get("accept-encoding", "")):
        content = gzip.compress(content, 5)
        extra["Content-Encoding"] = "gzip"
    pairs = [*extra.items(), ("Content-Type", kind), ("Content-Length", str(len(content)))]
    if "Cache-Control" not in extra:
        pairs.append(("Cache-Control", "no-store"))
    pairs += [("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer")]
    return status, pairs, content


def serve(app, host, port):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self._answer("GET", b"")

        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if too_big(self.path, length):
                # Read what was sent (within reason) so the reply is not lost to a reset.
                if 0 < length <= 1_000_000:
                    self.rfile.read(length)
                self.send_error(413)
                return
            self._answer("POST", self.rfile.read(length))

        def _answer(self, method, body):
            headers = {k.lower(): v for k, v in self.headers.items()}
            headers["x-client"] = self.client_address[0]  # never taken from the sender
            status, pairs, content = respond(app, method, self.path, headers, body)
            self.send_response(status)
            for name, value in pairs:
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(content)

        def log_message(self, *args):
            pass  # the screens poll every second

    return ThreadingHTTPServer((host, port), Handler)
