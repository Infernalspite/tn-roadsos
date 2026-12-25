"""Model decoding, blurring and the camera feed. Skipped without the detector libraries.

Run them with:  .venv\\Scripts\\python -m unittest
"""
import importlib.util
import json
import tempfile
import time
import unittest
from pathlib import Path

from firstdoor.detect.track import Detection, Tracker
from tests.test_live import HOST, make_app, PASSWORD

HAVE_NUMPY = importlib.util.find_spec("numpy") is not None
HAVE_CV2 = HAVE_NUMPY and importlib.util.find_spec("cv2") is not None
if HAVE_NUMPY:
    import numpy as np
if HAVE_CV2:
    import cv2


@unittest.skipUnless(HAVE_NUMPY, "numpy not installed")
class Model(unittest.TestCase):
    def raw(self, *found):
        """A YOLOX output with (stride-8 cell x, y, width px, height px, class, score)."""
        from firstdoor.detect import model

        out = np.zeros((model.ANCHORS, 85), dtype=np.float32)
        for col, row, width, height, cls, score in found:
            index = row * (model.SIZE // 8) + col
            out[index, 2:4] = np.log(width / 8), np.log(height / 8)
            out[index, 4] = 1
            out[index, 5 + cls] = score
        return out

    def test_boxes_come_back_in_the_frames_own_pixels(self):
        from firstdoor.detect import model

        found = model.decode(self.raw((10, 20, 80, 40, 2, 0.9)), ratio=0.5)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].kind, "vehicle")
        np.testing.assert_allclose(found[0].box, (80, 280, 240, 360), atol=0.5)

    def test_overlapping_boxes_of_one_thing_are_merged(self):
        from firstdoor.detect import model

        found = model.decode(self.raw((10, 20, 80, 80, 3, 0.9), (11, 20, 80, 80, 3, 0.6),
                                      (60, 60, 40, 80, 0, 0.8)), ratio=1)
        self.assertEqual(sorted((d.kind, round(d.score, 1)) for d in found),
                         [("person", 0.8), ("two_wheeler", 0.9)])

    def test_things_that_are_not_road_users_are_ignored(self):
        from firstdoor.detect import model

        self.assertEqual(model.decode(self.raw((10, 20, 80, 80, 16, 0.9)), ratio=1), [])  # a dog


@unittest.skipUnless(HAVE_CV2, "detector libraries not installed")
class Pictures(unittest.TestCase):
    def test_heads_and_plates_are_blurred_and_the_rest_is_not(self):
        from firstdoor.detect import video

        frame = np.random.default_rng(1).integers(0, 255, (400, 600, 3), dtype=np.uint8)
        tracker = Tracker()
        tracks = tracker.update([Detection("person", (50, 50, 110, 250), 0.9),
                                 Detection("vehicle", (300, 100, 500, 300), 0.9)], 0)
        blurred = video.blur_private(frame.copy(), tracks)

        def changed(x1, y1, x2, y2):
            return float(np.mean(np.abs(blurred[y1:y2, x1:x2].astype(int)
                                        - frame[y1:y2, x1:x2].astype(int))))

        self.assertGreater(changed(60, 55, 100, 85), 20)     # head
        self.assertGreater(changed(360, 230, 440, 260), 20)  # plate
        self.assertEqual(changed(60, 150, 100, 240), 0)      # legs
        self.assertEqual(changed(0, 320, 600, 400), 0)       # road


@unittest.skipUnless(HAVE_CV2, "detector libraries not installed")
class Rate(unittest.TestCase):
    def test_the_chosen_number_of_frames_is_analysed(self):
        from firstdoor.detect import video

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            path = Path(tmp) / "a.avi"
            write_video(path, seconds=4)
            seen = []
            result = video.analyse(path, lambda frame: seen.append(1) or [], fps=5)
            self.assertEqual(len(seen), 20)
            self.assertAlmostEqual(result["duration"], 4.0, delta=0.11)


def write_video(path, seconds=8, fps=10):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), fps, (640, 360))
    for _ in range(int(seconds * fps)):
        writer.write(np.full((360, 640, 3), 90, dtype=np.uint8))
    writer.release()


class Crashing:
    """Stands in for the model: a bike runs into a car at 2 s."""

    def __init__(self):
        self.n = 0

    def __call__(self, frame):
        t = min(self.n / 10, 2.0)
        self.n += 1
        bike, car = 60 + 120 * t, 460 - 70 * t
        return [Detection("two_wheeler", (bike - 25, 170, bike + 25, 230), 0.9),
                Detection("vehicle", (car - 60, 160, car + 60, 240), 0.9)]


@unittest.skipUnless(HAVE_CV2, "detector libraries not installed")
class Feed(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        write_video(self.tmp / "crash.avi")

    def test_a_crash_in_the_video_reaches_the_operator_with_a_clip(self):
        from firstdoor.detect import feeds

        app = make_app(self.tmp / "state")
        app.cameras[0].video = str(self.tmp / "crash.avi")
        app.feeds = feeds.Feeds(self.tmp, app.cameras, Crashing, app.camera_alert,
                                real_time=False, fps=10)
        self.addCleanup(app.feeds.stop_all)
        app.feeds.start("C01")
        deadline = time.time() + 30
        while app.feeds.status("C01")["running"] and time.time() < deadline:
            time.sleep(0.05)
        status = app.feeds.status("C01")
        self.assertEqual((status["finished"], status["alerts"], status["error"]), (True, 1, ""))
        self.assertGreater(status["speed"], 0)  # video seconds per real second

        incident = app.control.all()[0]
        self.assertEqual((incident["source"], incident["status"]), ("camera", "alert"))
        self.assertEqual(incident["detail"]["vehicles"], 2)
        clip = incident["detail"]["clip"]
        self.assertEqual(clip["fps"], 10)
        self.assertGreaterEqual(clip["frames"], 30)
        staff = {"host": HOST, "cookie": f"session={app.auth.login('boss', PASSWORD, '')}"}
        status, kind, body = app.handle("GET", f"/clips/{incident['id']}/0.jpg", staff, b"")
        self.assertEqual((status, kind, body[:2]), (200, "image/jpeg", b"\xff\xd8"))
        self.assertEqual(app.handle("GET", "/frame/C01.jpg", staff, b"")[0], 200)
        state = json.loads(app.handle("GET", "/api/state", staff, b"")[2])
        self.assertTrue(state["detector"])
        seen = json.loads(app.handle("GET", "/api/camera/stats?id=C01", staff, b"")[2])
        self.assertEqual((seen["total"]["vehicle"], seen["total"]["two_wheeler"]), (1, 1))
        self.assertEqual((seen["alerts"], seen["duration"], seen["finished"]), (1, 8.0, True))
        self.assertGreater(len(seen["speed"]), 2)
        self.assertEqual(app.handle("GET", "/api/camera/stats?id=C01", {"host": HOST}, b"")[0], 401)

    def test_a_missing_video_is_explained(self):
        from firstdoor.detect import feeds

        app = make_app(self.tmp / "state")
        app.cameras[0].video = "nowhere.mp4"
        app.feeds = feeds.Feeds(self.tmp, app.cameras, Crashing, app.camera_alert)
        with self.assertRaisesRegex(ValueError, "nowhere.mp4"):
            app.feeds.start("C01")
        with self.assertRaisesRegex(ValueError, "no video"):
            app.feeds.start("C02")


if __name__ == "__main__":
    unittest.main()
