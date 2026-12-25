"""What one camera has seen, counted for the camera screen.

Every number comes from the tracker's own boxes. Speeds are in body-lengths per second
(see crash.py): a picture alone cannot give kilometres per hour.
"""
import threading

KINDS = ("person", "two_wheeler", "vehicle")
ACROSS, DOWN = 48, 27      # heat map cells
ZONE_ACROSS, ZONE_DOWN = 4, 3
SPEED_AFTER_S = 0.5        # a new track has no speed until it has moved for this long
STILL = 0.2                # body-lengths per second, the crash rule's "stopped"
STOOD_S = 3.0
KEEP_SECONDS = 600


class Stats:
    def __init__(self):
        self.lock = threading.Lock()
        self.now = dict.fromkeys(KINDS, 0)
        self.seen = {}  # track id -> kind, first and last time, seconds stopped
        self.heat = [[0] * ACROSS for _ in range(DOWN)]
        self.zones = [set() for _ in range(ZONE_ACROSS * ZONE_DOWN)]
        self.speeds = {}  # video second -> [vehicle sum, vehicle n, person sum, person n]
        self.most = 0

    def update(self, tracks, t, width, height, speed_of):
        """One analysed frame. speed_of(track id) is in body-lengths per second."""
        with self.lock:
            self.now = dict.fromkeys(KINDS, 0)
            for track in tracks:
                self.now[track.kind] += 1
                entry = self.seen.setdefault(
                    track.id, {"kind": track.kind, "first": t, "last": t, "stopped": 0.0})
                x1, y1, x2, y2 = track.box
                across = min(max((x1 + x2) / 2 / width, 0), 0.999999)
                down = min(max((y1 + y2) / 2 / height, 0), 0.999999)
                self.heat[int(down * DOWN)][int(across * ACROSS)] += 1
                self.zones[int(down * ZONE_DOWN) * ZONE_ACROSS
                           + int(across * ZONE_ACROSS)].add(track.id)
                step, entry["last"] = min(t - entry["last"], 1.0), t
                if t - entry["first"] < SPEED_AFTER_S:
                    continue
                speed = speed_of(track.id) or 0.0
                if speed < STILL:
                    entry["stopped"] += step
                bucket = self.speeds.setdefault(int(t), [0.0, 0, 0.0, 0])
                at = 2 if track.kind == "person" else 0
                bucket[at] += speed
                bucket[at + 1] += 1
            self.most = max(self.most, len(tracks))
            for second in list(self.speeds)[:-KEEP_SECONDS]:
                del self.speeds[second]

    def snapshot(self):
        with self.lock:
            total = dict.fromkeys(KINDS, 0)
            for entry in self.seen.values():
                total[entry["kind"]] += 1
            stopped = sorted(((number, e["kind"], round(e["stopped"], 1))
                              for number, e in self.seen.items() if e["stopped"] > 0),
                             key=lambda row: (-row[2], row[0]))
            mean = lambda total_, n: round(total_ / n, 2) if n else None
            return {
                "now": dict(self.now), "total": total, "most_at_once": self.most,
                "heat": [list(row) for row in self.heat],
                "zones": [len(ids) for ids in self.zones],
                "speed": [[second, mean(a, b), mean(c, d)]
                          for second, (a, b, c, d) in self.speeds.items()],
                "stopped": [list(row) for row in stopped[:12]],
                "stood": sum(1 for row in stopped if row[2] >= STOOD_S),
            }
