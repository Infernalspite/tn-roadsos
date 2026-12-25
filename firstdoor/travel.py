"""Travel times: OSRM when online, a marked straight-line estimate otherwise."""
import json
import math
import time
import urllib.request
from pathlib import Path

from firstdoor.data import DataError

OSRM = "https://router.project-osrm.org/table/v1/driving/"
USER_AGENT = "firstdoor-prototype"
ROAD_FACTOR = 1.4      # assumption: road km per straight-line km
ESTIMATE_KMH = 25      # assumption: speed used when no routed time is cached
MAX_COORDS = 100       # OSRM demo server limit per request
PAUSE_SECONDS = 1.1    # at least 1 s between requests to the demo server


def haversine_km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6371.0 * math.asin(math.sqrt(a))


def estimate(a, b):
    """(minutes, road km) between two (lat, lon) points."""
    km = haversine_km(*a, *b) * ROAD_FACTOR
    return km / ESTIMATE_KMH * 60, km


class TravelTable:
    """Minutes between ids. points remembers where each id was when timed."""

    def __init__(self):
        self.points = {}
        self.times = {}  # origin -> destination -> [minutes, km, source]

    @classmethod
    def load(cls, path):
        table = cls()
        path = Path(path)
        if path.exists():
            try:
                stored = json.loads(path.read_text(encoding="utf-8"))
                table.points, table.times = stored["points"], stored["times"]
            except (ValueError, KeyError):
                raise DataError(f"{path} is damaged. Delete it and run 'times' again.")
        return table

    def save(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(
            json.dumps({"points": self.points, "times": self.times}, separators=(",", ":"),
                       sort_keys=True),
            encoding="utf-8")

    def set_point(self, pid, lat, lon):
        here = [round(lat, 6), round(lon, 6)]
        if pid in self.points and self.points[pid] != here:
            self.times.pop(pid, None)
            for row in self.times.values():
                row.pop(pid, None)
        self.points[pid] = here

    def set(self, origin, destination, minutes, km, source):
        self.times.setdefault(origin, {})[destination] = [round(minutes, 2), round(km, 2), source]

    def has(self, origin, destination):
        return origin == destination or destination in self.times.get(origin, {})

    def _entry(self, origin, destination):
        if origin == destination:
            return [0, 0, "osrm"]
        try:
            return self.times[origin][destination]
        except KeyError:
            raise DataError(f"no travel time from {origin} to {destination}. Run 'times'.")

    def minutes(self, origin, destination):
        return self._entry(origin, destination)[0]

    def source(self, origin, destination):
        return self._entry(origin, destination)[2]


def grid_points(cfg):
    """(id, lat, lon) every grid_spacing_m inside the radius around the centre."""
    if cfg.center_lat is None or cfg.center_lon is None:
        return []
    step, radius = cfg.grid_spacing_m, cfg.radius_km * 1000
    reach = int(radius // step)
    dlat = step / 111320
    dlon = step / (111320 * math.cos(math.radians(cfg.center_lat)))
    return [(f"G{i}_{j}", cfg.center_lat + i * dlat, cfg.center_lon + j * dlon)
            for i in range(-reach, reach + 1) for j in range(-reach, reach + 1)
            if math.hypot(i, j) * step <= radius]


def _places(stands, hospitals, grid):
    destinations = [(h.id, h.lat, h.lon) for h in hospitals]
    origins = [(s.id, s.lat, s.lon) for s in stands] + destinations + list(grid)
    ids = [p[0] for p in origins]
    clash = sorted({i for i in ids if ids.count(i) > 1})
    if clash:
        raise DataError(f"a stand and a hospital share the id {clash[0]}")
    return origins, destinations


def fill_estimates(table, stands, hospitals, grid=()):
    """Make every needed pair present. Returns how many were newly estimated."""
    origins, destinations = _places(stands, hospitals, grid)
    for pid, lat, lon in origins:
        table.set_point(pid, lat, lon)
    added = 0
    for origin, lat, lon in origins:
        for dest, dlat, dlon in destinations:
            if not table.has(origin, dest):
                table.set(origin, dest, *estimate((lat, lon), (dlat, dlon)), "estimate")
                added += 1
    return added


def http_get(url):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def _chunks(items, size):
    return [items[i:i + size] for i in range(0, len(items), size)]


def fetch_times(table, stands, hospitals, grid=(), get=http_get, sleep=time.sleep, say=None):
    """Ask OSRM for every pair still estimated. Returns the number of failed requests."""
    fill_estimates(table, stands, hospitals, grid)
    origins, destinations = _places(stands, hospitals, grid)
    requests = []
    for dests in _chunks(destinations, MAX_COORDS // 2):
        wanted = [o for o in origins
                  if any(o[0] != d[0] and table.source(o[0], d[0]) == "estimate" for d in dests)]
        requests += [(src, dests) for src in _chunks(wanted, MAX_COORDS - len(dests))]

    failed = in_a_row = 0
    for number, (sources, dests) in enumerate(requests):
        if number:
            sleep(PAUSE_SECONDS)
        coords = ";".join(f"{lon:.6f},{lat:.6f}" for _, lat, lon in sources + dests)
        src = ";".join(str(i) for i in range(len(sources)))
        dst = ";".join(str(i) for i in range(len(sources), len(sources) + len(dests)))
        url = f"{OSRM}{coords}?sources={src}&destinations={dst}&annotations=duration,distance"
        try:
            answer = get(url)
            if answer.get("code") != "Ok":
                raise ValueError(answer.get("message") or answer.get("code"))
        except (OSError, ValueError) as err:
            failed, in_a_row = failed + 1, in_a_row + 1
            if say:
                say(f"  OSRM request {number + 1}/{len(requests)} failed: {err}")
            if in_a_row == 3:
                failed += len(requests) - number - 1
                break
            continue
        in_a_row = 0
        for i, source in enumerate(sources):
            for j, dest in enumerate(dests):
                seconds, metres = answer["durations"][i][j], answer["distances"][i][j]
                if source[0] != dest[0] and seconds is not None:
                    table.set(source[0], dest[0], seconds / 60, (metres or 0) / 1000, "osrm")
    return failed
