"""The made-up case the tests share."""
from datetime import date, timedelta

from firstdoor.data import Config, Hospital
from firstdoor.travel import TravelTable

AS_OF = date(2026, 12, 25)


def config(**over):
    values = dict(
        city="Testville", center_lat=12.0, center_lon=77.0, radius_km=10, as_of=AS_OF,
        T_minutes=15, nearest_tolerance_minutes=5, fracture_tolerance_minutes=10,
        stale_days=30, grid_spacing_m=500, language="en", doctor_reviewed=False,
    )
    values.update(over)
    return Config(**values)


def hospital(hid, checked_days_ago=1, name=None, lat=12.0, lon=77.0, **caps):
    """caps: emergency='yes' sets both day and night; neuro_night='no' overrides."""
    full = {}
    for base in ("emergency", "ct", "neuro", "ortho", "surgeon"):
        for period in ("day", "night"):
            key = f"{base}_{period}"
            full[key] = caps.get(key, caps.get(base, "no"))
    checked = None if checked_days_ago is None else AS_OF - timedelta(days=checked_days_ago)
    return Hospital(
        id=hid, name=name or hid, lat=lat, lon=lon, caps=full,
        checked_by="T", checked_on=checked,
    )


def toy_hospitals():
    return [
        hospital("near", emergency="yes"),
        hospital("mid", emergency="yes", ct="yes", neuro="yes", ortho="yes", neuro_night="no"),
        hospital("far", emergency="yes", ct="yes", neuro="yes"),
        hospital("stale", checked_days_ago=60, emergency="yes", ct="yes", neuro="yes",
                 ortho="yes", surgeon="yes"),
        hospital("unknown", emergency="unknown"),
    ]


def toy_table():
    table = TravelTable()
    for hid, minutes in (("near", 8), ("mid", 19), ("far", 35), ("stale", 3), ("unknown", 4)):
        table.set("S", hid, minutes, minutes * 0.4, "osrm")
    table.set("near", "mid", 14, 5.6, "osrm")
    return table
