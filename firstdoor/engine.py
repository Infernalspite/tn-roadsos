"""The destination rule and what counts as a right answer.

Anything unknown counts as "no", and an entry older than stale_days drops off.
"""
from dataclasses import dataclass

CATEGORIES = ("airway_bleeding", "head", "fracture")
CARD_ROWS = ("airway_bleeding", "head", "fracture", "unsure")


@dataclass
class Option:
    id: str
    minutes: float
    source: str  # "osrm" or "estimate"


@dataclass
class Recommendation:
    category: str
    period: str
    primary: "Option | None" = None
    backup: "Option | None" = None
    next_door: "Option | None" = None
    nearest: "Option | None" = None


def is_stale(h, cfg):
    return h.checked_on is None or (cfg.as_of - h.checked_on).days > cfg.stale_days


def has_emergency(h, period, cfg):
    return not is_stale(h, cfg) and h.capability("emergency", period) == "yes"


def has_head(h, period, cfg):
    return (has_emergency(h, period, cfg) and h.capability("ct", period) == "yes"
            and h.capability("neuro", period) == "yes")


def has_ortho(h, period, cfg):
    return has_emergency(h, period, cfg) and h.capability("ortho", period) == "yes"


_TESTS = {"head": has_head, "fracture": has_ortho}


def _ranked(origin, hospitals, table, test, period, cfg):
    found = [Option(h.id, table.minutes(origin, h.id), table.source(origin, h.id))
             for h in hospitals if test(h, period, cfg)]
    return sorted(found, key=lambda o: (o.minutes, o.id))


def _other(options, primary):
    return next((o for o in options if o.id != primary.id), None)


def recommend(origin, category, period, hospitals, table, cfg, T=None):
    T = cfg.T_minutes if T is None else T
    result = Recommendation(category, period)
    emergencies = _ranked(origin, hospitals, table, has_emergency, period, cfg)
    if not emergencies:
        return result  # nothing checked nearby: the card says call 112
    result.nearest = nearest = emergencies[0]
    pool = emergencies

    if category == "head":
        capable = _ranked(origin, hospitals, table, has_head, period, cfg)
        if capable and capable[0].minutes - nearest.minutes <= T:
            result.primary = capable[0]
            pool = capable if len(capable) > 1 else emergencies
        else:
            result.primary = nearest
            result.next_door = capable[0] if capable else None
    elif category == "fracture":
        ortho = _ranked(origin, hospitals, table, has_ortho, period, cfg)
        result.primary = ortho[0] if ortho else nearest
        pool = ortho or emergencies
    else:  # airway_bleeding and unsure never bypass the nearest emergency
        result.primary = nearest

    result.backup = _other(pool, result.primary)
    return result


def right_capability(category, period, hospitals, cfg):
    """Hospitals that can treat this injury, at any distance."""
    test = _TESTS.get(category, has_emergency)
    found = {h.id for h in hospitals if test(h, period, cfg)}
    return found or {h.id for h in hospitals if has_emergency(h, period, cfg)}


def acceptable(origin, category, period, hospitals, table, cfg, T=None):
    """Ids a driver at `origin` may name and be counted right."""
    T = cfg.T_minutes if T is None else T
    rec = recommend(origin, category, period, hospitals, table, cfg, T)
    if rec.primary is None:
        return set()

    def within(test, limit):
        return {o.id for o in _ranked(origin, hospitals, table, test, period, cfg)
                if o.minutes <= limit}

    if category == "head" and has_head(_by_id(hospitals, rec.primary.id), period, cfg):
        return within(has_head, rec.nearest.minutes + T)
    if category == "fracture" and has_ortho(_by_id(hospitals, rec.primary.id), period, cfg):
        return within(has_ortho, rec.primary.minutes + cfg.fracture_tolerance_minutes)
    return within(has_emergency, rec.nearest.minutes + cfg.nearest_tolerance_minutes)


def _by_id(hospitals, hid):
    return next(h for h in hospitals if h.id == hid)


def minutes_lost(origin, named, category, period, hospitals, table, cfg):
    """Extra minutes if the named hospital cannot treat this and one that can exists.

    Waiting at the wrong hospital is ignored, so this is a low estimate.
    """
    test = _TESTS.get(category, has_emergency)
    capable = _ranked(origin, hospitals, table, test, period, cfg)
    if not capable or any(o.id == named for o in capable):
        return None
    best = capable[0]
    return max(0.0, table.minutes(origin, named) + table.minutes(named, best.id) - best.minutes)
