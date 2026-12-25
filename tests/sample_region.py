"""A tiny made-up corner of Chennai for tests. None of these places are real findings."""
from datetime import date

from firstdoor import data, region

TODAY = date(2026, 12, 25)


def place(number, kind, name, lat, lon=80.20, flags=(), phone="", ta=""):
    return {"id": f"osm-node-{number}", "kind": kind, "name": name, "ta": ta, "lat": lat,
            "lon": lon, "phone": phone, "flags": list(flags)}


# 0.01 degrees of latitude is 1.11 km, about 4 minutes by the estimate.
PLACES = [
    place(1, "hospital", "Corner Clinic", 13.010, phone="044 1111"),
    place(2, "hospital", "Sankara Eye Hospital", 13.001, flags=["specialist"]),
    place(3, "hospital", "Day Care", 13.002, flags=["closed"]),
    place(4, "hospital", "Government Medical College Hospital", 13.035, flags=["govt", "major"],
          phone="044 4444", ta="அரசு மருத்துவக் கல்லூரி மருத்துவமனை"),
    place(5, "hospital", "Far General Hospital", 13.200),
    place(6, "police", "Guindy Police Station", 13.005),
    place(7, "puncture", "Ravi Tyres", 13.004),
    place(8, "repair", "Anna Motors", 13.006),
    place(9, "showroom", "City Bikes", 13.007),
    place(10, "town", "Guindy", 13.008),
    place(11, "ambulance", "108 Stand", 13.009),
]
UNITS = [data.Ambulance("A01", "SIMULATED 108 unit, Guindy", 13.02, 80.20),
         data.Ambulance("A02", "SIMULATED 108 unit, Far", 13.30, 80.20)]


def checked(number, **caps):
    """A hospital row as typed after a phone call."""
    full = {f"{c}_{p}": caps.get(c, "no") for c in data.CAPABILITIES for p in data.PERIODS}
    return data.Hospital(id=f"osm-node-{number}", name="Corner Clinic", lat=13.010, lon=80.20,
                         caps=full, checked_by="TS", checked_on=TODAY)


def sample():
    return region.Region(PLACES, [[[80.0, 12.8], [80.4, 12.8], [80.4, 13.4], [80.0, 12.8]]],
                         [[[80.1, 13.0], [80.3, 13.0]]], "2026-12-25")


def cfg():
    return data.Config(as_of=TODAY)
