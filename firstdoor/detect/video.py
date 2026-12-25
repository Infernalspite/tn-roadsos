"""Reading a video, watching it for a crash, and keeping a short blurred clip."""
from collections import deque

import cv2

from firstdoor.detect.crash import CrashRule
from firstdoor.detect.stats import Stats
from firstdoor.detect.track import Tracker

SAMPLE_FPS = 5  # frames analysed per video second: what a laptop CPU can keep up with
CLIP_BEFORE_S = CLIP_AFTER_S = 2.5
KEEP_S = 12
SHOW_WIDTH = 960
TRAIL_S = 3.0
# Blue, green, red order. The same three colours as the screen's charts.
COLOURS = {"person": (136, 168, 0), "two_wheeler": (36, 102, 231), "vehicle": (237, 140, 51)}
NAMES = {"person": "person", "two_wheeler": "two-wheeler", "vehicle": "vehicle"}


def open_video(path):
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise ValueError(f"cannot read the video {path}")
    return capture


def frames(capture, sample_fps=SAMPLE_FPS):
    """(video time in seconds, picture), sample_fps of them each second."""
    fps = capture.get(cv2.CAP_PROP_FPS) or 25
    number, due = 0, 0.0
    while True:
        ok, frame = capture.read()
        if not ok:
            return
        if number / fps >= due - 1e-6:
            yield number / fps, frame
            due += 1 / sample_fps
        number += 1


def _smear(frame, x1, y1, x2, y2):
    """Pixelate one region, coarse enough that it cannot be read back."""
    high, wide = frame.shape[:2]
    x1, x2 = max(int(x1), 0), min(int(x2) + 1, wide)
    y1, y2 = max(int(y1), 0), min(int(y2) + 1, high)
    if x2 - x1 < 2 or y2 - y1 < 2:
        return
    small = cv2.resize(frame[y1:y2, x1:x2], (3, 3), interpolation=cv2.INTER_AREA)
    frame[y1:y2, x1:x2] = cv2.resize(small, (x2 - x1, y2 - y1), interpolation=cv2.INTER_NEAREST)


def blur_private(frame, tracks):
    """Where a head or a number plate usually is. Rough: check before publishing."""
    for track in tracks:
        x1, y1, x2, y2 = track.box
        wide, high = x2 - x1, y2 - y1
        if track.kind == "person":
            if wide > high:  # lying: the head may be at either end
                _smear(frame, x1, y1, x1 + wide * 0.25, y2)
                _smear(frame, x2 - wide * 0.25, y1, x2, y2)
            else:
                _smear(frame, x1, y1, x2, y1 + high * 0.25)
        else:
            _smear(frame, x1 + wide * 0.2, y1 + high * 0.55, x2 - wide * 0.2, y1 + high * 0.9)
    return frame


def draw(frame, tracks, paths=None):
    """Boxes with name tags, and where each thing has been for the last few seconds."""
    for track in tracks:
        colour = COLOURS[track.kind]
        path = (paths or {}).get(track.id)
        if path:
            trail = [(int(p.x), int((p.y + p.box[3]) / 2)) for p in path
                     if path[-1].t - p.t <= TRAIL_S]
            for a, b in zip(trail, trail[1:]):
                cv2.line(frame, a, b, colour, 2, cv2.LINE_AA)
            if len(trail) > 1:
                cv2.circle(frame, trail[-1], 3, colour, -1, cv2.LINE_AA)
        x1, y1, x2, y2 = (int(v) for v in track.box)
        cv2.rectangle(frame, (x1, y1), (x2, y2), colour, 2, cv2.LINE_AA)
        label = f"{NAMES[track.kind]} {track.id}"
        (wide, high), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
        top = max(y1 - high - 8, 0)
        cv2.rectangle(frame, (x1, top), (x1 + wide + 8, top + high + 8), colour, -1)
        cv2.putText(frame, label, (x1 + 4, top + high + 3), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                    (12, 16, 18), 1, cv2.LINE_AA)
    return frame


def duration(capture):
    """Seconds of video, or 0 when the file does not say."""
    fps = capture.get(cv2.CAP_PROP_FPS) or 25
    return max(capture.get(cv2.CAP_PROP_FRAME_COUNT), 0) / fps


def encode(frame):
    scale = min(1, SHOW_WIDTH / frame.shape[1])
    if scale < 1:
        frame = cv2.resize(frame, None, fx=scale, fy=scale)
    return cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])[1].tobytes()


class Watcher:
    """One camera: detector, tracker and rule, plus the last few seconds as pictures."""

    def __init__(self, detector, thresholds=None):
        self.detector = detector
        self.tracker, self.rule, self.stats = Tracker(), CrashRule(thresholds), Stats()
        self.recent = deque()  # (t, jpeg)
        self.people = self.vehicles = 0

    def step(self, t, frame):
        """(new alerts, this frame blurred and boxed, as JPEG)."""
        tracks = self.tracker.update(self.detector(frame), t)
        alerts = self.rule.check(tracks, t)
        self.people = sum(1 for k in tracks if k.kind == "person")
        self.vehicles = len(tracks) - self.people
        self.stats.update(tracks, t, frame.shape[1], frame.shape[0],
                          lambda number: self.rule.paths[number][-1].speed)
        picture = encode(draw(blur_private(frame.copy(), tracks), tracks, self.rule.paths))
        self.recent.append((t, picture))
        while self.recent and t - self.recent[0][0] > KEEP_S:
            self.recent.popleft()
        return alerts, picture

    def clip(self, impact):
        return [picture for t, picture in self.recent
                if impact - CLIP_BEFORE_S <= t <= impact + CLIP_AFTER_S]


def analyse(path, detector, thresholds=None, fps=SAMPLE_FPS):
    """Run a whole video. {"duration": seconds, "alerts": [...]}"""
    capture = open_video(path)
    try:
        watcher, alerts, last = Watcher(detector, thresholds), [], 0
        for t, frame in frames(capture, fps):
            alerts += watcher.step(t, frame)[0]
            last = t
    finally:
        capture.release()
    return {"duration": last + 1 / fps, "alerts": alerts}
