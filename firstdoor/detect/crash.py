"""When is it a possible crash?

A track slows or swerves sharply and then stays still, together with either two
vehicles meeting or a person lying still beside a two-wheeler. It only ever raises
an alert for a person to check.

Speeds are in body-lengths per second (the square root of a box's area), so the same
numbers serve a near and a far camera. All thresholds are our first guesses.
"""
import math
from collections import deque
from dataclasses import dataclass

WHEELED = ("two_wheeler", "vehicle")


@dataclass
class Thresholds:
    moving: float = 1.0          # faster than this is moving fast
    still: float = 0.2           # slower than this is stopped
    speed_window_s: float = 0.5
    sharp_window_s: float = 0.8  # fast to stopped (or a swerve) within this is sharp
    swerve_degrees: float = 60
    still_seconds: float = 3.0
    touch_gap: float = 0.1       # body-lengths apart that still counts as touching
    lying_ratio: float = 1.2     # a box this much wider than tall is someone lying
    beside: float = 2.0          # body-lengths from a two-wheeler
    quiet_seconds: float = 30    # one alert per spot in this time
    quiet_radius: float = 3.0


@dataclass
class _Point:
    t: float
    x: float
    y: float
    box: tuple
    speed: float = 0.0

    @property
    def size(self):
        return math.sqrt(max((self.box[2] - self.box[0]) * (self.box[3] - self.box[1]), 1))


def _gap(a, b):
    """Pixels between two boxes; 0 when they overlap."""
    return math.hypot(max(a[0] - b[2], b[0] - a[2], 0), max(a[1] - b[3], b[1] - a[3], 0))


def _distance(a, b):
    return math.hypot(a.x - b.x, a.y - b.y)


class CrashRule:
    def __init__(self, thresholds=None):
        self.th = thresholds or Thresholds()
        self.paths, self.kinds = {}, {}
        self.stopped = {}  # track id -> (impact time, where it came to rest, rest time)
        self.alerted = []  # (time, point)

    def check(self, tracks, t):
        """Feed the tracks seen in this frame. Returns the new alerts."""
        for track in tracks:
            self._remember(track, t)
        for tid in [i for i, path in self.paths.items() if t - path[-1].t > 10]:
            del self.paths[tid], self.kinds[tid]
            self.stopped.pop(tid, None)
        for track in tracks:
            self._watch_for_stop(track.id, t)
        alerts = []
        for tid in list(self.stopped):
            alert = self._judge(tid, t)
            if alert:
                alerts.append(alert)
        return alerts

    # -- movement --------------------------------------------------------------

    def _remember(self, track, t):
        x1, y1, x2, y2 = track.box
        point = _Point(t, (x1 + x2) / 2, (y1 + y2) / 2, track.box)
        path = self.paths.setdefault(track.id, deque(maxlen=200))
        self.kinds[track.id] = track.kind
        past = self._before(path, t - self.th.speed_window_s)
        if past:
            point.speed = _distance(point, past) / ((point.size + past.size) / 2) / (t - past.t)
        elif path:
            point.speed = path[-1].speed
        path.append(point)

    @staticmethod
    def _before(path, t):
        return next((p for p in reversed(path) if p.t <= t + 1e-6), None)

    def _watch_for_stop(self, tid, t):
        path, th = self.paths[tid], self.th
        now = path[-1]
        if tid in self.stopped or now.speed >= th.still:
            return
        recent = [p for p in path if t - th.sharp_window_s <= p.t]
        fast = [p for p in recent if p.speed >= th.moving]
        impact = fast[-1].t if fast else self._swerved(recent)
        if impact is not None:
            self.stopped[tid] = (max(impact - th.speed_window_s / 2, 0), now, t)

    def _swerved(self, recent):
        """The time of a sharp change of direction while moving, or None."""
        headings = []
        for a, b in zip(recent, recent[1:]):
            if b.speed >= self.th.moving and _distance(a, b) > 2:
                headings.append((b.t, math.atan2(b.y - a.y, b.x - a.x)))
        for t, angle in headings[1:]:
            turn = abs((angle - headings[0][1] + math.pi) % (2 * math.pi) - math.pi)
            if math.degrees(turn) > self.th.swerve_degrees:
                return t
        return None

    # -- judging a stop ----------------------------------------------------------

    def _judge(self, tid, t):
        impact, rest, since = self.stopped[tid]
        path, th = self.paths[tid], self.th
        moved_on = _distance(path[-1], rest) > 0.5 * rest.size
        lost = t - path[-1].t > 1.5
        too_old = t - since > th.still_seconds + 3
        if moved_on or lost or too_old:
            del self.stopped[tid]
            return None
        if t - since < th.still_seconds:
            return None
        met = self._met(tid, impact)
        down, wheels = self._person_down(rest, t)
        if not met and not down:
            return None
        del self.stopped[tid]
        for when, spot in self.alerted:
            if t - when < th.quiet_seconds and _distance(rest, spot) < th.quiet_radius * rest.size:
                return None
        self.alerted.append((t, rest))
        involved = set(met) | set(wheels)
        if self.kinds[tid] in WHEELED and (met or wheels):
            involved.add(tid)
        boxes = [rest.box] + [self.paths[i][-1].box for i in involved]
        return {
            "impact": round(impact, 1), "raised": round(t, 1), "vehicles": len(involved),
            "two_wheeler": any(self.kinds[i] == "two_wheeler" for i in involved),
            "person_down": bool(down),
            "box": [min(b[0] for b in boxes), min(b[1] for b in boxes),
                    max(b[2] for b in boxes), max(b[3] for b in boxes)],
        }

    def _met(self, tid, impact):
        """Vehicles that came together with this one around the impact."""
        if self.kinds[tid] not in WHEELED:
            return []
        mine = self.paths[tid]
        found = []
        for other, path in self.paths.items():
            if other == tid or self.kinds[other] not in WHEELED:
                continue
            touching = any(
                self._touching(mine, p) for p in path if impact - 1 <= p.t <= impact + 2)
            earlier = [p for p in path if impact - 2 <= p.t <= impact - 0.8]
            # Already side by side before the stop is a queue or a parked row, not a meeting.
            if touching and not (earlier and self._touching(mine, earlier[-1])):
                found.append(other)
        return found

    def _touching(self, mine, point):
        near = self._before(mine, point.t)
        return bool(near and point.t - near.t < 0.3
                    and _gap(near.box, point.box) <= self.th.touch_gap * near.size)

    def _person_down(self, rest, t):
        """(lying still people beside a two-wheeler, those two-wheelers)."""
        th = self.th
        people, wheels = [], []
        for pid, path in self.paths.items():
            p = path[-1]
            wide, high = p.box[2] - p.box[0], p.box[3] - p.box[1]
            if (self.kinds[pid] != "person" or t - p.t > 0.5 or p.speed >= th.still
                    or wide < th.lying_ratio * high
                    or _distance(p, rest) > th.beside * rest.size):
                continue
            for wid, other in self.paths.items():
                w = other[-1]
                if (self.kinds[wid] == "two_wheeler" and t - w.t <= 5
                        and _distance(p, w) <= th.beside * w.size):
                    people.append(pid)
                    wheels.append(wid)
        return people, wheels
