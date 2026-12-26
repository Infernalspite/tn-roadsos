"""The local server behind the citizen, controller and hospital dashboards."""
import asyncio
import gzip
import http.client
import json
import tempfile
import threading
import unittest
import urllib.request
from dataclasses import replace
from pathlib import Path

import run
from firstdoor import data, hosted, live, public, store
from tests import sample_region

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "sample"
HOST = "127.0.0.1:8000"
PASSWORD = "correct-horse"
CAMERAS = [data.Site("C01", "Practice camera", 13.0067, 80.2206, video="videos/vtest.avi"),
           data.Site("C02", "Camera with no video", 13.05, 80.2)]
REPORT = {"source": "bystander", "lat": 13.0, "lon": 80.2}


def make_app(state, **options):
    options.setdefault("store", store.Store(":memory:"))
    app = live.App(ROOT, sample_region.sample(), [], sample_region.cfg(), sample_region.UNITS,
                   [replace(c) for c in CAMERAS], state, **options)
    app.auth.create("boss", PASSWORD, "state")
    app.auth.create("desk", PASSWORD, "hospital", hospital_id="osm-node-1")
    app.auth.create("south", PASSWORD, "district", district="Madurai")
    return app


class Base(unittest.TestCase):
    options = {}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name)
        self.app = make_app(self.state, **self.options)
        self.boss = self.sign_in("boss")

    def sign_in(self, name):
        reply = self.app.handle("POST", "/api/login", {"host": HOST, "content-type": "application/json"},
                                json.dumps({"username": name, "password": PASSWORD}).encode())
        self.assertEqual(reply[0], 200, reply[2])
        cookie = reply.headers["Set-Cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        return cookie.split(";")[0]

    def get(self, path, host=HOST, who=None, client=""):
        headers = {"host": host, "x-client": client}
        if who:
            headers["cookie"] = who
        return self.app.handle("GET", path, headers, b"")

    def read(self, path, who="boss", expect=200):
        status, _, body = self.get(path, who=self.boss if who == "boss" else who)
        self.assertEqual(status, expect, (path, body[:200]))
        return json.loads(body)

    def post(self, path, payload, expect=200, who="boss", **headers):
        sent = {"host": HOST, "content-type": "application/json", **headers}
        if who:
            sent["cookie"] = self.boss if who == "boss" else who
        status, _, body = self.app.handle("POST", path, sent, json.dumps(payload).encode())
        self.assertEqual(status, expect, (path, body))
        return json.loads(body)

    def public_report(self, lat=13.0, lon=80.2, **extra):
        return self.post("/api/report", {"lat": lat, "lon": lon, **extra}, who=None)


class Public(Base):
    def test_anyone_can_report_and_is_told_where_to_go(self):
        made = self.public_report(injured=2, note="bike and bus")
        self.assertEqual(made["incident"]["asking"]["name"], "Corner Clinic")
        self.assertIn("backup", made["incident"])
        self.assertTrue(made["token"])
        self.assertNotIn("tokens", made["incident"])
        seen = self.read(f"/api/mine?id={made['incident']['id']}&token={made['token']}", who=None)
        self.assertEqual(seen["ambulance"]["simulated"], True)

    def test_a_report_is_private_to_the_person_who_made_it(self):
        made = self.public_report()
        iid = made["incident"]["id"]
        self.read(f"/api/mine?id={iid}&token=wrong", who=None, expect=403)
        self.post("/api/answer", {"id": iid, "token": "wrong", "answers": {}}, expect=403, who=None)
        self.post("/api/answer", {"id": iid, "answers": {}}, expect=403, who=None)
        self.post("/api/answer", {"id": iid, "token": made["token"],
                                  "answers": {"breathing": "yes"}}, who=None)

    def test_the_public_cannot_see_or_press_control_room_things(self):
        for path in ("/api/state", "/api/analytics", "/api/hospitals", "/api/callnext",
                     "/timeline.csv", "/api/audit", "/api/users", "/frame/C01.jpg"):
            self.assertEqual(self.get(path)[0], 401, path)
        for path in ("/api/confirm", "/api/reset", "/api/reply", "/api/check", "/api/camera",
                     "/api/decide", "/api/redirect"):
            self.post(path, {}, expect=401, who=None)
        for path in ("/control", "/hospital"):
            status, _, _ = reply = self.get(path)
            self.assertEqual((status, reply.headers["Location"].split("?")[0]), (303, "/login"))

    def test_a_public_report_is_always_from_a_person_at_the_scene(self):
        self.post("/api/report", {"lat": 13.0, "lon": 80.2, "source": "camera"}, who=None)
        self.assertEqual(self.read("/api/state")["incidents"][0]["source"], "bystander")

    def test_one_phone_cannot_flood_the_control_room(self):
        sent = [self.app.handle("POST", "/api/report", {"host": HOST, "x-client": "9.9.9.9",
                "content-type": "application/json"},
                json.dumps({"lat": 13.0 + n / 50, "lon": 80.2}).encode())[0] for n in range(9)]
        self.assertEqual(sent.count(429), 3)

    def test_turned_away_and_coming_by_auto(self):
        made = self.public_report()
        iid, token = made["incident"]["id"], made["token"]
        mine = {"id": iid, "token": token}
        self.assertEqual(self.post("/api/coming", {**mine, "vehicle": "auto"}, who=None)
                         ["coming"]["vehicle"], "auto")
        self.post("/api/position", {**mine, "lat": 13.005, "lon": 80.2}, who=None)
        moved = self.post("/api/turned_away", {**mine, "why": "emergency",
                          "hospital_id": made["incident"]["asking"]["id"]}, who=None)
        self.assertEqual(moved["asking"]["name"], "Government Medical College Hospital")
        self.post("/api/decide", {"id": iid, "number": 0, "confirmed": True})
        self.assertIn("osm-node-1", self.read("/api/state")["refusals"])

    def test_text_is_read_and_offered_back_not_sent(self):
        found = self.post("/api/understand", {"text": "Guindy pakkathula accident, rendu per"},
                          who=None)
        self.assertEqual((found["place"]["name"], found["injured"]), ("Guindy", 2))
        self.assertEqual(self.read("/api/state")["incidents"], [])

    def test_the_drill_is_graded_and_counted_without_names(self):
        question = self.read("/api/drill", who=None)
        self.assertNotIn("door", question)
        result = self.post("/api/drill", {"key": question["key"],
                           "chosen": question["choices"][0]["id"]}, who=None)
        self.assertIn(result["basis"], ("map", "phone"))
        self.assertEqual(self.read("/api/analytics")["drill"]["n"], 1)


class Tracking(Base):
    def test_the_reporter_follows_the_steps_without_seeing_notes(self):
        made = self.public_report()
        self.assertEqual([s["what"] for s in made["incident"]["steps"]],
                         ["reported", "ambulance", "asked"])
        self.assertNotIn("note", made["incident"]["steps"][0])

    def test_everyone_can_see_which_hospitals_were_phoned_but_not_by_whom(self):
        self.assertEqual(self.read("/api/checked", who=None), {})
        caps = {"emergency_day": "yes", "ct_night": "no"}
        self.post("/api/check", {"hospital_id": "osm-node-1", "caps": caps, "note": "night desk"})
        seen = self.read("/api/checked", who=None)
        self.assertEqual(list(seen), ["osm-node-1"])
        # What was said on the phone is public, lines left unknown are not listed.
        self.assertEqual(seen["osm-node-1"]["caps"], caps)
        self.assertNotIn("boss", json.dumps(seen))
        self.assertNotIn("night desk", json.dumps(seen))


class Staff(Base):
    def test_report_to_arrival_through_the_screens(self):
        iid = self.post("/api/report", {**REPORT, "source": "112"})["incident"]["id"]
        asked = self.post("/api/answer", {"id": iid, "answers": {"breathing": "yes"}})
        first = asked["asking"]["id"]
        again = self.post("/api/reply", {"id": iid, "hospital_id": first, "accept": False,
                                         "why": "emergency"})
        self.assertNotEqual(again["asking"]["id"], first)
        self.assertEqual(list(self.read("/api/state")["refusals"]), [first])
        self.post("/api/reply", {"id": iid, "hospital_id": again["asking"]["id"], "accept": True})
        self.assertEqual(self.post("/api/arrived", {"id": iid})["status"], "arrived")
        status, kind, body = self.get("/timeline.csv", who=self.boss)
        self.assertEqual((status, kind.split(";")[0]), (200, "text/csv"))
        self.assertIn(b"cannot_take", body)
        self.assertEqual(self.app.store.count("accidents"), 1)
        self.assertGreaterEqual(len(self.read("/api/audit")), 3)

    def test_the_hospital_desk_sees_where_a_vehicle_on_its_way_is(self):
        desk = self.sign_in("desk")
        made = self.public_report()
        mine = {"id": made["incident"]["id"], "token": made["token"]}
        self.post("/api/coming", {**mine, "vehicle": "auto"}, who=None)
        self.post("/api/position", {**mine, "lat": 13.005, "lon": 80.2}, who=None)
        seen = self.read("/api/desk", who=desk)
        self.assertEqual(seen["requests"][0]["position"]["lat"], 13.005)
        self.assertEqual(set(seen["hospital"]), {"id", "name", "phone", "lat", "lon"})

    def test_a_hospital_desk_answers_only_for_itself(self):
        desk = self.sign_in("desk")
        made = self.public_report()
        seen = self.read("/api/desk", who=desk)
        self.assertEqual((seen["hospital"]["name"], len(seen["requests"])), ("Corner Clinic", 1))
        self.assertNotIn("tokens", seen["requests"][0])
        iid = made["incident"]["id"]
        self.post("/api/reply", {"id": iid, "hospital_id": "osm-node-4", "accept": True},
                  expect=403, who=desk)
        self.post("/api/reply", {"id": iid, "hospital_id": "osm-node-1", "accept": True}, who=desk)
        self.post("/api/confirm", {"id": iid}, expect=403, who=desk)
        self.assertEqual(self.get("/api/state", who=desk)[0], 403)

    def test_a_district_controller_sees_only_that_district(self):
        south = self.sign_in("south")
        self.public_report()
        self.assertEqual(self.read("/api/state", who=south)["incidents"], [])
        iid = self.read("/api/state")["incidents"][0]["id"]
        self.post("/api/reject", {"id": iid}, expect=403, who=south)
        self.post("/api/reset", {}, expect=403, who=south)

    def test_a_phone_check_is_recorded_and_used(self):
        caps = {f"{c}_{p}": "yes" for c in ("emergency", "ct", "neuro") for p in ("day", "night")}
        self.post("/api/check", {"hospital_id": "osm-node-4", "caps": caps, "note": "rang"})
        self.assertEqual(self.read("/api/hospitals")["checks"]["osm-node-4"]["checked_by"], "boss")
        made = self.public_report()
        self.assertEqual(made["incident"]["asking"]["name"], "Government Medical College Hospital")
        desk = self.sign_in("desk")
        self.post("/api/check", {"hospital_id": "osm-node-4", "caps": caps}, expect=403, who=desk)
        self.post("/api/check", {"hospital_id": "osm-node-1", "caps": caps}, who=desk)
        self.assertEqual({r["id"] for r in self.read("/api/callnext")} & {"osm-node-4"}, set())
        coverage = self.read("/api/coverage?period=night")
        self.assertIn("checked", {c["basis"] for c in coverage["centres"]})

    def test_analytics_and_practice_history_stay_apart(self):
        self.public_report()
        self.assertEqual(self.read("/api/analytics")["metrics"]["total"], 1)
        self.post("/api/practice", {"action": "load"})
        found = self.read("/api/analytics")
        self.assertEqual(found["metrics"]["total"], 1)
        self.assertGreater(found["practice"], 0)
        self.assertTrue(all(s["synthetic"] and s["place"] for s in found["hotspots"]))
        self.post("/api/practice", {"action": "clear"})
        self.assertEqual(self.read("/api/analytics")["practice"], 0)

    def test_the_state_controller_adds_logins(self):
        self.post("/api/users", {"username": "new", "password": "long-enough", "role": "dispatcher"})
        self.assertIn("new", [u["username"] for u in self.read("/api/users")])
        self.assertNotIn("hash", json.dumps(self.read("/api/users")))
        self.post("/api/logout", {})
        self.assertEqual(self.get("/api/state", who=self.boss)[0], 401)

    def test_a_camera_alert_appears_at_the_camera(self):
        self.app.camera_alert("C01", {"vehicles": 2, "two_wheeler": True, "person_down": False,
                                      "impact": 3.0}, [b"jpg"], 5)
        incident = self.read("/api/state")["incidents"][0]
        self.assertEqual((incident["place"], incident["status"], incident["lat"]),
                         ("Practice camera", "alert", 13.0067))
        self.assertEqual(self.get(f"/clips/{incident['id']}/0.jpg", who=self.boss)[0], 200)
        self.assertEqual(self.get(f"/clips/{incident['id']}/0.jpg")[0], 403)

    def test_camera_counts_need_a_login_and_the_detector(self):
        self.assertEqual(self.get("/api/camera/stats?id=C01")[0], 401)
        said = self.read("/api/camera/stats?id=C01", expect=400)
        self.assertIn("detector", said["error"])

    def test_the_map_places_and_chat(self):
        self.assertEqual(len(self.read("/api/places", who=None)["places"]),
                         len(sample_region.PLACES))
        shapes = self.read("/api/map", who=None)
        self.assertEqual((len(shapes["outline"]), len(shapes["roads"])), (1, 1))
        reply = self.post("/api/ask", {"text": "police", "lang": "ta", "lat": 13.0, "lon": 80.2},
                          who=None)
        self.assertEqual(reply["places"][0]["name"], "Guindy Police Station")
        self.assertRegex(reply["text"], "[\u0b80-\u0bff]")
        self.post("/api/ask", {"text": "x" * 600, "lang": "en"}, expect=400, who=None)

    def test_reset_clears_the_practice_run(self):
        self.public_report()
        self.post("/api/reset", {})
        self.assertEqual(self.read("/api/state")["incidents"], [])
        self.assertEqual(self.app.store.count("accidents"), 0)
        self.assertEqual(make_app(self.state).control.all(), [])

    def test_mistakes_come_back_as_messages(self):
        self.assertIn("no incident", self.post("/api/confirm", {"id": "I9"}, expect=400)["error"])
        self.assertIn("missing", self.post("/api/confirm", {}, expect=400)["error"])
        self.assertIn("number", self.post("/api/report", {**REPORT, "lat": "x"},
                                          expect=400)["error"])
        self.assertIn("Tamil Nadu", self.post("/api/report", {**REPORT, "lat": 28.6},
                                              expect=400, who=None)["error"])
        status, _, _ = self.app.handle(
            "POST", "/api/report", {"host": HOST, "content-type": "application/json"}, b"{nope")
        self.assertEqual(status, 400)
        self.assertEqual(self.get("/nothing")[0], 404)

    def test_the_pages_are_served_and_the_old_screens_are_gone(self):
        for path in ("/", "/login", "/drill", "/sw.js", "/app/common.js", "/app/common.css",
                     "/app/map.js"):
            self.assertEqual(self.get(path)[0], 200, path)
        for path in ("/control", "/hospital?id=x"):
            self.assertEqual(self.get(path, who=self.boss)[0], 200, path)
        for path in ("/scene", "/test"):
            self.assertEqual(self.get(path)[0], 404, path)

    def test_no_file_outside_the_app_folder_is_served(self):
        for path in ("/app/../run.py", "/app/..%2Frun.py", "/clips/..%2F..%2F/0.jpg", "/run.py",
                     "/data/sample/hospitals.csv", "/out/live/first_login.txt"):
            self.assertIn(self.get(path, who=self.boss)[0], (404,), path)


class Guard(Base):
    def test_other_websites_cannot_post(self):
        self.post("/api/report", REPORT, expect=403, origin="http://evil.example")
        self.post("/api/report", REPORT, expect=415, **{"content-type": "text/plain"})
        self.post("/api/report", REPORT, origin=f"http://{HOST}")

    def test_only_local_names_are_answered(self):
        self.assertEqual(self.get("/", host="evil.example:8000")[0], 403)
        self.assertEqual(self.get("/", host="localhost:8000")[0], 200)
        self.assertEqual(self.get("/", host="192.168.1.5:8000")[0], 403)


class Lan(Base):
    options = {"lan": True}

    def test_a_phone_on_the_hotspot_reaches_it_by_address(self):
        self.assertEqual(self.get("/", host="192.168.1.5:8000")[0], 200)
        self.assertEqual(self.get("/", host="evil.example")[0], 403)


class Socket(Base):
    def setUp(self):
        super().setUp()
        server = live.serve(self.app, "127.0.0.1", 0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.port = server.server_address[1]

    def test_a_real_request(self):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/report", data=json.dumps(REPORT).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=10) as response:
            self.assertEqual(json.load(response)["incident"]["id"], "I001")

    def test_long_answers_are_compressed_for_a_slow_network(self):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        self.addCleanup(connection.close)
        connection.request("GET", "/api/strings", headers={"Accept-Encoding": "gzip"})
        response = connection.getresponse()
        self.assertEqual(response.getheader("Content-Encoding"), "gzip")
        self.assertIn("ta", json.loads(gzip.decompress(response.read())))


class ByHand(Base):
    """What the control room and the desk can decide, and what the new screens read."""

    def two_reports(self):
        first = self.public_report(13.0, 80.2, injured=1)
        second = self.public_report(13.012, 80.2, injured=3)  # too far apart to merge by itself
        return first, second

    def test_an_operator_merges_two_reports_and_both_reporters_follow(self):
        first, second = self.two_reports()
        kept, other = first["incident"]["id"], second["incident"]["id"]
        self.assertNotEqual(kept, other)
        merged = self.post("/api/merge", {"id": kept, "other": other})
        self.assertEqual((len(merged["reports"]), merged["priority"], merged["merged_from"]),
                         (2, "high", [other]))
        incidents = {i["id"]: i for i in self.read("/api/state")["incidents"]}
        self.assertEqual((incidents[other]["status"], incidents[other]["merged_into"]),
                         ("rejected", kept))
        mine = self.read(f"/api/mine?id={other}&token={second['token']}", who=None)
        self.assertEqual(mine["id"], kept)
        # One accident, not two, and not a false alarm.
        analytics = self.read("/api/analytics")
        self.assertEqual((analytics["metrics"]["total"], len(analytics["series"])), (1, 1))
        self.post("/api/merge", {"id": kept, "other": kept}, expect=400)

    def test_an_operator_chooses_the_ambulance_but_only_a_free_one(self):
        first, second = self.two_reports()
        units = {i["id"]: i["ambulance"]["id"] for i in self.read("/api/state")["incidents"]}
        iid = first["incident"]["id"]
        other_unit = units[second["incident"]["id"]]
        self.post("/api/assign", {"id": iid, "ambulance_id": other_unit}, expect=400)
        self.post("/api/reject", {"id": second["incident"]["id"]})
        moved = self.post("/api/assign", {"id": iid, "ambulance_id": other_unit})
        self.assertEqual(moved["ambulance"]["id"], other_unit)

    def test_the_desk_says_it_has_seen_the_request_and_keeps_a_history(self):
        made = self.public_report()
        iid = made["incident"]["id"]
        desk = self.sign_in("desk")
        request = self.read("/api/desk", who=desk)["requests"][0]
        self.assertEqual((request["seen"], request["lat"] > 0), (False, True))
        self.post("/api/seen", {"id": iid, "hospital_id": "osm-node-1"}, who=desk)
        self.assertTrue(self.read("/api/desk", who=desk)["requests"][0]["seen"])
        self.post("/api/seen", {"id": iid, "hospital_id": "osm-node-4"}, expect=403, who=desk)
        self.post("/api/reply", {"id": iid, "hospital_id": "osm-node-1", "accept": False,
                                 "why": "ct"}, who=desk)
        history = self.read("/api/desk", who=desk)["history"]
        self.assertEqual([(row["id"], row["outcome"]) for row in history], [(iid, "refused")])

    def test_counts_for_the_front_page_need_no_login_and_name_nothing(self):
        self.public_report()
        found = self.read("/api/overview", who=None)
        self.assertEqual((found["active"], found["total"], found["ambulances"]), (1, 1, 2))
        self.assertEqual(set(found), {"active", "accepted", "total", "checked", "ambulances",
                                      "ambulances_free"})

    def test_practice_rows_are_always_marked(self):
        self.public_report()
        self.post("/api/practice", {"action": "load"})
        series = self.read("/api/analytics")["series"]
        self.assertEqual(sum(not row["synthetic"] for row in series), 1)
        self.assertEqual(sum(row["synthetic"] for row in series), 120)

    def test_the_public_cannot_use_the_new_buttons(self):
        for path in ("/api/merge", "/api/assign", "/api/seen"):
            self.post(path, {}, expect=401, who=None)


class NewScreens(Base):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        built = Path(tmp.name)
        (built / "assets").mkdir()
        (built / "index.html").write_text("<title>app</title>", encoding="utf-8")
        (built / "assets" / "index-abc.js").write_text("1", encoding="utf-8")
        self.options = {"web": built}
        super().setUp()

    def test_every_screen_is_the_same_page_and_data_is_still_guarded(self):
        for path in ("/", "/app/reports/I001", "/control/map", "/hospital"):
            status, kind, body = self.get(path)
            self.assertEqual((status, kind[:9], body), (200, "text/html", b"<title>app</title>"), path)
        reply = self.get("/assets/index-abc.js")
        self.assertEqual(reply[0], 200)
        self.assertIn("immutable", reply.headers["Cache-Control"])
        self.assertEqual(self.get("/api/state")[0], 401)
        for path in ("/assets/../index.html", "/assets/missing.js", "/secret.txt"):
            self.assertEqual(self.get(path)[0], 404, path)


class Hosted(Base):
    """The public demo behind a host's HTTPS proxy: one async app answers every address."""

    def setUp(self):
        super().setUp()
        self.site = hosted.asgi_for(self.app)

    def ask(self, method, target, payload=None, headers=(), body=b""):
        path, _, query = target.partition("?")
        sent = {"host": "demo.example", **{k.lower(): v for k, v in dict(headers).items()}}
        if payload is not None:
            body, sent["content-type"] = json.dumps(payload).encode(), "application/json"
        scope = {"type": "http", "method": method, "path": path, "query_string": query.encode(),
                 "headers": [(k.encode(), v.encode()) for k, v in sent.items()]}
        coming, out = [{"type": "http.request", "body": body}], []

        async def receive():
            return coming.pop(0)

        async def send(message):
            out.append(message)

        asyncio.run(self.site(scope, receive, send))
        replied = {k.decode(): v.decode() for k, v in out[0]["headers"]}
        return out[0]["status"], replied, out[1]["body"]

    def test_a_rewritten_address_reaches_the_page_that_was_asked_for(self):
        status, headers, body = self.ask("GET", "/api/index?__path=api%2Foverview")
        self.assertEqual((status, "ambulances" in json.loads(body)), (200, True))
        self.assertEqual(headers["x-robots-tag"], "noindex")
        self.assertEqual(headers["cache-control"], "no-store")
        self.assertEqual(hosted.original_target("/api/index?__path=api/mine&id=I1&token=a%2Bb"),
                         "/api/mine?id=I1&token=a%2Bb")
        self.assertEqual(hosted.original_target("/api/index?__path="), "/")
        self.assertEqual(hosted.original_target("/api/overview"), "/api/overview")

    def test_buttons_work_from_the_same_site_only_and_the_cookie_is_https_only(self):
        who = {"username": "boss", "password": PASSWORD}
        status, headers, _ = self.ask("POST", "/api/login", who, {"Origin": "https://demo.example"})
        self.assertEqual(status, 200)
        self.assertIn("Secure", headers["set-cookie"])
        for origin in ("https://evil.example", "http://localhost", "http://demo.example"):
            self.assertEqual(self.ask("POST", "/api/login", who, {"Origin": origin})[0], 403, origin)

    def test_the_flood_limit_counts_each_visitor_the_proxy_names(self):
        def send(address, n):
            return self.ask("POST", "/api/report", {"lat": 13.0 + n / 50, "lon": 80.2},
                            {"X-Forwarded-For": address})[0]

        self.assertEqual([send("9.9.9.9", n) for n in range(9)].count(429), 3)
        self.assertEqual(send("8.8.8.8", 9), 200)

    def test_an_oversized_upload_is_refused(self):
        self.assertEqual(self.ask("POST", "/api/report", body=b"x" * (live.MAX_BODY + 1))[0], 413)


class Languages(unittest.TestCase):
    def test_tamil_has_every_line_english_has(self):
        def keys(value, path=""):
            if isinstance(value, dict):
                return {k for key, v in value.items() for k in keys(v, f"{path}.{key}")}
            return {path}

        read = lambda code: json.loads((ROOT / "strings" / f"{code}.json").read_text("utf-8"))
        self.assertEqual(keys(read("en")) ^ keys(read("ta")), set())

    def test_the_dashboards_get_english_and_tamil_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            status, _, body = make_app(tmp).handle("GET", "/api/strings", {"host": HOST}, b"")
            self.assertEqual(status, 200)
            self.assertEqual(sorted(json.loads(body)), ["en", "ta"])


class PublicCopy(unittest.TestCase):
    def test_cameras_and_ambulances_lose_their_names(self):
        ds = data.load_dataset(SAMPLE)
        args = run.parser().parse_args(["live", "--data", str(SAMPLE)])
        _, cfg, table, _ = run.prepare(args)
        hidden, times = public.anonymise(ds, cfg, table)
        self.assertEqual([c.name for c in hidden.cameras], ["Camera 1", "Camera 2"])
        self.assertEqual(hidden.cameras[0].video, ds.cameras[0].video)
        self.assertEqual(hidden.ambulances[0].name, "Ambulance 1")
        self.assertGreater(times.minutes("A01", "C01"), 0)
        self.assertGreater(times.minutes("C01", "A"), 0)

    def test_export_writes_places_without_video_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            public.export_public(ROOT, SAMPLE, Path(tmp) / "pub")
            text = (Path(tmp) / "pub" / "cameras.csv").read_text(encoding="utf-8")
            self.assertNotIn("vtest", text)
            self.assertIn("Camera 1", text)
            self.assertTrue((Path(tmp) / "pub" / "ambulances.csv").exists())


if __name__ == "__main__":
    unittest.main()
