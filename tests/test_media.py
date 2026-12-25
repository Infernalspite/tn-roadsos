"""Video and voice recordings sent from the scene."""
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path

from firstdoor import live
from tests.test_live import HOST, PASSWORD, REPORT, make_app

VIDEO = b"\x00\x00\x00\x18ftypmp42" + bytes(range(256)) * 80  # about 20 KB, over the JSON cap


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name)
        self.app = make_app(self.state)
        token = self.app.auth.login("boss", PASSWORD, "")
        self.cookie = f"session={token}"
        self.iid = self.post_json("/api/report", REPORT)["incident"]["id"]

    def post_json(self, path, payload):
        status, _, body = self.app.handle(
            "POST", path, {"host": HOST, "content-type": "application/json", "cookie": self.cookie},
            json.dumps(payload).encode())
        self.assertEqual(status, 200, body)
        return json.loads(body)

    def send(self, body=VIDEO, kind="video/mp4", iid=None, expect=200, **headers):
        sent = {"host": HOST, "content-type": kind, "cookie": self.cookie, **headers}
        status, _, answer = self.app.handle("POST", f"/api/media/{iid or self.iid}", sent, body)
        self.assertEqual(status, expect, answer)
        return json.loads(answer)

    def get(self, path):
        return self.app.handle("GET", path, {"host": HOST, "cookie": self.cookie}, b"")


class Receiving(Base):
    def test_only_the_reporter_or_staff_may_add_or_hear_a_recording(self):
        made = json.loads(self.app.handle(
            "POST", "/api/report", {"host": HOST, "content-type": "application/json"},
            json.dumps({"lat": 13.3, "lon": 80.2}).encode())[2])
        iid, token = made["incident"]["id"], made["token"]
        anyone = {"host": HOST, "content-type": "video/mp4"}
        self.assertEqual(self.app.handle("POST", f"/api/media/{iid}", anyone, VIDEO)[0], 403)
        self.assertEqual(
            self.app.handle("POST", f"/api/media/{iid}?token={token}", anyone, VIDEO)[0], 200)
        self.assertEqual(self.app.handle("GET", f"/media/{iid}/1.mp4", {"host": HOST}, b"")[0], 403)
        self.assertEqual(self.app.handle(
            "GET", f"/media/{iid}/1.mp4?token={token}", {"host": HOST}, b"")[0], 200)

    def test_a_photo_can_be_sent(self):
        incident = self.send(kind="image/jpeg")
        self.assertEqual(incident["media"], [{"kind": "image", "file": "1.jpg"}])

    def test_a_video_reaches_the_incident_and_can_be_played(self):
        incident = self.send()
        self.assertEqual(incident["media"], [{"kind": "video", "file": "1.mp4"}])
        self.assertEqual(incident["events"][-1]["what"], "recording")
        self.assertIsNotNone(incident["ambulance"])  # help did not wait for the upload
        status, kind, body = self.get(f"/media/{self.iid}/1.mp4")
        self.assertEqual((status, kind, body), (200, "video/mp4", VIDEO))

    def test_the_kinds_phones_record(self):
        self.send(kind="audio/webm;codecs=opus")
        self.send(kind="video/quicktime")
        incident = self.send(kind="audio/x-m4a")
        self.assertEqual([(m["kind"], m["file"]) for m in incident["media"]],
                         [("audio", "1.weba"), ("video", "2.mov"), ("audio", "3.m4a")])
        self.assertEqual(self.get(f"/media/{self.iid}/2.mov")[1], "video/mp4")
        self.assertEqual(self.get(f"/media/{self.iid}/1.weba")[1], "audio/webm")

    def test_only_recordings_are_taken(self):
        self.send(kind="text/html", expect=415)
        self.send(kind="application/octet-stream", expect=415)
        self.send(body=b"", expect=400)
        self.send(origin="http://evil.example", expect=403)
        self.send(iid="I999", expect=400)
        self.assertFalse((self.state / "media" / "I999").exists())

    def test_size_and_number_are_limited(self):
        self.assertIn("shorter", self.send(body=b"x" * (live.MAX_MEDIA + 1), expect=413)["error"])
        for _ in range(5):
            self.send()
        self.assertIn("5 recordings", self.send(expect=400)["error"])
        self.assertEqual(len(list((self.state / "media" / self.iid).iterdir())), 5)

    def test_a_closed_incident_takes_no_more(self):
        self.post_json("/api/answer", {"id": self.iid, "answers": {"breathing": "yes"}})
        asked = self.app.control.view(self.iid)["asking"]["id"]
        self.post_json("/api/reply", {"id": self.iid, "hospital_id": asked, "accept": True})
        self.send()  # still on the way
        self.post_json("/api/arrived", {"id": self.iid})
        self.send(expect=400)

    def test_nothing_else_can_be_fetched_and_reset_deletes_recordings(self):
        self.send()
        for path in (f"/media/{self.iid}/2.mp4", f"/media/{self.iid}/..%2F..%2Frun.py",
                     "/media/I001/../../run.py", f"/media/{self.iid}/1.py"):
            self.assertEqual(self.get(path)[0], 404, path)
        self.post_json("/api/reset", {})
        self.assertFalse((self.state / "media").exists())


class OverTheNetwork(Base):
    def setUp(self):
        super().setUp()
        server = live.serve(self.app, "127.0.0.1", 0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.port = server.server_address[1]

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        self.addCleanup(connection.close)
        connection.request(method, path, body, headers or {})
        response = connection.getresponse()
        return response, response.read()

    def test_a_large_upload_is_accepted_and_played_in_pieces(self):
        response, _ = self.request("POST", f"/api/media/{self.iid}", VIDEO,
                                   {"Content-Type": "video/mp4", "Cookie": self.cookie})
        self.assertEqual(response.status, 200)
        response, body = self.request("GET", f"/media/{self.iid}/1.mp4",
                                      headers={"Range": "bytes=10-19", "Cookie": self.cookie})
        self.assertEqual((response.status, body), (206, VIDEO[10:20]))
        self.assertEqual(response.getheader("Content-Range"), f"bytes 10-19/{len(VIDEO)}")
        response, body = self.request("GET", f"/media/{self.iid}/1.mp4",
                                      headers={"Range": "bytes=-5", "Cookie": self.cookie})
        self.assertEqual(body, VIDEO[-5:])
        response, _ = self.request("GET", f"/media/{self.iid}/1.mp4",
                                   headers={"Range": "bytes=999999-", "Cookie": self.cookie})
        self.assertEqual(response.status, 416)
        response, body = self.request("GET", f"/media/{self.iid}/1.mp4",
                                      headers={"Cookie": self.cookie})
        self.assertEqual((response.status, response.getheader("Accept-Ranges"), len(body)),
                         (200, "bytes", len(VIDEO)))

    def test_the_buttons_still_refuse_large_bodies(self):
        response, _ = self.request("POST", "/api/report", b"x" * 20_000,
                                   {"Content-Type": "application/json"})
        self.assertEqual(response.status, 413)


if __name__ == "__main__":
    unittest.main()
