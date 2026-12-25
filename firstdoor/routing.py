"""Road travel times and routes from OSRM, with a straight-line fallback.

Only coordinates are sent. With no get function (offline) everything is an estimate.
"""
import time

from firstdoor import travel

ROUTE = "https://router.project-osrm.org/route/v1/driving/"
WAIT_AFTER_FAILURE = 60  # seconds: an offline control room must not stall on every report
TIMEOUT = 4


def http_get(url):
    import json
    import urllib.request
    request = urllib.request.Request(url, headers={"User-Agent": travel.USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return json.load(response)


def _at(point):
    return (round(point[0], 4), round(point[1], 4))


def _coords(points):
    return ";".join(f"{lon:.5f},{lat:.5f}" for lat, lon in points)


class Router:
    def __init__(self, get=None, clock=time.time):
        self.get, self.clock = get, clock
        self.times, self.paths, self.failed_at = {}, {}, None

    def _ask(self, url):
        if not self.get or (self.failed_at is not None
                            and self.clock() - self.failed_at < WAIT_AFTER_FAILURE):
            return None
        try:
            answer = self.get(url)
            if answer.get("code") != "Ok":
                raise ValueError(answer.get("code"))
        except (OSError, ValueError, KeyError, AttributeError):
            self.failed_at = self.clock()
            return None
        self.failed_at = None
        return answer

    def prefetch(self, origin, destinations):
        """destinations: (key, lat, lon). Fills the cache with road minutes from origin."""
        wanted = [(lat, lon) for _, lat, lon in destinations
                  if (_at(origin), _at((lat, lon))) not in self.times][:travel.MAX_COORDS - 1]
        if not wanted:
            return
        which = ";".join(str(n) for n in range(1, len(wanted) + 1))
        answer = self._ask(f"{travel.OSRM}{_coords([origin, *wanted])}?sources=0"
                           f"&destinations={which}&annotations=duration")
        if answer:
            for point, seconds in zip(wanted, answer["durations"][0]):
                if seconds is not None:
                    self.times[_at(origin), _at(point)] = round(seconds / 60, 2)

    def cached(self, origin, destination):
        return self.times.get((_at(origin), _at(destination)))

    def path(self, a, b):
        """[[lon, lat], ...] along roads, or the straight line."""
        key = (_at(a), _at(b))
        if key not in self.paths:
            answer = self._ask(f"{ROUTE}{_coords([a, b])}?overview=simplified&geometries=geojson")
            if not answer:
                return [[a[1], a[0]], [b[1], b[0]]]
            self.paths[key] = answer["routes"][0]["geometry"]["coordinates"]
        return self.paths[key]
