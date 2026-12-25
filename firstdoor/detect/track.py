"""Following each thing from frame to frame.

Our own small version of ByteTrack's two-stage matching (Zhang et al. 2022): sure
detections are matched first, then faint ones may only keep an existing track alive.
A constant-velocity guess stands in for ByteTrack's Kalman filter. One addition: a sure
detection with no overlap may still be matched if it is close and about the same size,
because at a few frames a second a fast two-wheeler moves further than its own box.
"""
import math
from dataclasses import dataclass

SURE, FAINT = 0.4, 0.1
MATCH_IOU = 0.2
REACH = 1.0  # body-lengths (square root of the box area) a thing may jump between frames
FORGET_AFTER_S = 1.5


@dataclass
class Detection:
    kind: str     # "person", "two_wheeler" or "vehicle"
    box: tuple    # x1, y1, x2, y2 in pixels
    score: float


def iou(a, b):
    wide = min(a[2], b[2]) - max(a[0], b[0])
    high = min(a[3], b[3]) - max(a[1], b[1])
    if wide <= 0 or high <= 0:
        return 0.0
    both = wide * high
    return both / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - both)


def _centre(box):
    return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2


def _area(box):
    return (box[2] - box[0]) * (box[3] - box[1])


def _nearness(track, detection, t):
    """Above 0 when the detection could be this track, closest highest."""
    old, new = _area(track.box), _area(detection.box)
    if not 0.5 <= new / max(old, 1) <= 2:
        return 0
    (ax, ay), (bx, by) = _centre(track.predicted(t)), _centre(detection.box)
    return 1 - math.hypot(bx - ax, by - ay) / (REACH * math.sqrt(max(old, 1)))


@dataclass
class Track:
    id: int
    kind: str
    box: tuple
    score: float
    last_t: float
    vx: float = 0.0
    vy: float = 0.0

    def predicted(self, t):
        dt = min(t - self.last_t, 0.5)
        x1, y1, x2, y2 = self.box
        return x1 + self.vx * dt, y1 + self.vy * dt, x2 + self.vx * dt, y2 + self.vy * dt

    def move_to(self, detection, t):
        dt = t - self.last_t
        if dt > 0:
            (ax, ay), (bx, by) = _centre(self.box), _centre(detection.box)
            self.vx = (self.vx + (bx - ax) / dt) / 2
            self.vy = (self.vy + (by - ay) / dt) / 2
        self.box, self.score, self.last_t = detection.box, detection.score, t


class Tracker:
    def __init__(self):
        self.tracks = []
        self._next = 1

    def update(self, detections, t):
        """Returns the tracks seen in this frame."""
        self.tracks = [k for k in self.tracks if t - k.last_t <= FORGET_AFTER_S]
        waiting, seen = list(self.tracks), []

        def match(group, fit, least):
            """Pair the best fits first. Returns the detections left over."""
            nonlocal waiting
            pairs = sorted(((fit(k, d), i, j) for i, k in enumerate(waiting)
                            for j, d in enumerate(group) if k.kind == d.kind), reverse=True)
            used_tracks, used = set(), set()
            for score, i, j in pairs:
                if score < least or i in used_tracks or j in used:
                    continue
                used_tracks.add(i)
                used.add(j)
                waiting[i].move_to(group[j], t)
                seen.append(waiting[i])
            waiting = [k for i, k in enumerate(waiting) if i not in used_tracks]
            return [d for j, d in enumerate(group) if j not in used]

        def overlap(k, d):
            return iou(k.predicted(t), d.box)

        sure = match([d for d in detections if d.score >= SURE], overlap, MATCH_IOU)
        sure = match(sure, lambda k, d: _nearness(k, d, t), 1e-6)
        match([d for d in detections if FAINT <= d.score < SURE], overlap, MATCH_IOU)
        for d in sure:
            track = Track(self._next, d.kind, d.box, d.score, t)
            self._next += 1
            self.tracks.append(track)
            seen.append(track)
        return seen
