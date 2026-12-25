"""Hospitals from OpenStreetMap, and the sheet for whoever is phoning them."""
import csv
import json
import re
import urllib.parse
import urllib.request
from html import escape
from pathlib import Path

from firstdoor import data, travel

OVERPASS = "https://overpass-api.de/api/interpreter"
# Rural block and sub-divisional hospitals are often mapped as healthcare=centre,
# not amenity=hospital, so they are asked for by name as well.
FILTERS = ('["amenity"="hospital"]',
           '["healthcare"]["name"~"(^|[^a-z])(CHC|SDH)([^a-z]|$)|community health|'
           'sub.?divisi|district head",i]')
# Unlikely to take an injured person: phone them after everything else.
SPECIALIST = re.compile(r"eye|netra|drushti|homeo|dental|maternity|ayush|ayurved", re.I)


def build_request(cfg):
    if cfg.center_lat is None or cfg.center_lon is None:
        raise data.DataError("set center_lat and center_lon in config.json first")
    around = f"(around:{int(cfg.radius_km * 1000)},{cfg.center_lat},{cfg.center_lon});"
    query = ("[out:json][timeout:60];\n("
             + "".join(f" {kind}{wanted}{around}" for wanted in FILTERS
                       for kind in ("node", "way", "relation"))
             + " );\nout center tags;")
    return urllib.request.Request(
        OVERPASS, data=urllib.parse.urlencode({"data": query}).encode(),
        headers={"User-Agent": travel.USER_AGENT})


def download(cfg):
    try:
        with urllib.request.urlopen(build_request(cfg), timeout=90) as response:
            return json.load(response)
    except (OSError, ValueError) as err:
        raise data.DataError(f"Overpass did not answer ({err}). Wait a minute and run again.")


def parse(answer, cfg):
    """Overpass elements as unchecked hospitals, nearest the centre first."""
    found = []
    for element in answer.get("elements", []):
        where = element.get("center", element)
        if "lat" not in where or "lon" not in where:
            continue
        tags = element.get("tags", {})
        hid = f"osm-{element['type']}-{element['id']}"
        found.append(data.Hospital(
            id=hid,
            name=tags.get("name:en") or tags.get("name") or f"Unnamed hospital ({hid})",
            lat=round(where["lat"], 6), lon=round(where["lon"], 6),
            phone=tags.get("phone") or tags.get("contact:phone") or "",
            caps={f"{c}_{p}": "" for c in data.CAPABILITIES for p in data.PERIODS},
            blood="", pmrahat_designated="", source="OpenStreetMap"))
    found.sort(key=lambda h: travel.haversine_km(cfg.center_lat, cfg.center_lon, h.lat, h.lon))
    return found


def merge(path, found):
    """Append hospitals whose id is new. Existing rows are never touched."""
    path = Path(path)
    known = {h.id for h in data.load_hospitals(path)}
    new = [h for h in found if h.id not in known]
    if not new:
        return []
    rows = [data.hospital_row(h) for h in new]
    if not path.exists():
        data.write_rows(path, data.HOSPITAL_COLUMNS, rows)
        return new
    try:
        text = path.read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError:  # ANSI file from Excel: rewrite once as UTF-8
        existing = data.read_rows(path, ["id"])
        columns = list(existing[0]) if existing else data.HOSPITAL_COLUMNS
        data.write_rows(path, columns, existing + rows)
        return new
    header = next(csv.reader([text.splitlines()[0]]))
    try:
        with open(path, "a", newline="", encoding="utf-8") as fh:
            if not text.endswith("\n"):
                fh.write("\r\n")
            csv.DictWriter(fh, fieldnames=header, extrasaction="ignore").writerows(rows)
    except PermissionError:
        raise data.DataError(f"cannot write {path}. Close it in Excel and run again.")
    return new


CALL_COLUMNS = ("Emergency", "CT", "Neurosurgeon", "Orthopaedic", "Surgeon", "Blood")


def write_call_list(path, hospitals, cfg):
    """A printable sheet: nearest first (specialist places last), with blank boxes."""
    def km(h):
        if h.lat is None or cfg.center_lat is None:
            return float("inf")
        return travel.haversine_km(cfg.center_lat, cfg.center_lon, h.lat, h.lon)

    body = []
    for h in sorted(hospitals, key=lambda h: (bool(SPECIALIST.search(h.name)), km(h))):
        distance = "" if km(h) == float("inf") else f"{km(h):.1f}"
        later = " <i>(specialist: phone last)</i>" if SPECIALIST.search(h.name) else ""
        blanks = "".join("<td></td>" for _ in CALL_COLUMNS)
        body.append(f"<tr><td>{escape(h.id)}</td><td>{escape(h.name)}{later}</td>"
                    f"<td>{escape(h.phone)}</td><td>{distance}</td>{blanks}<td></td></tr>")
    heads = "".join(f"<th>{c}<br>day / night</th>" for c in CALL_COLUMNS[:-1]) + "<th>Blood</th>"
    page = f"""<!doctype html><meta charset="utf-8"><title>Call list</title>
<style>@page{{size:A4 landscape;margin:8mm}}body{{font:11px 'Segoe UI',sans-serif}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #444;padding:4px}}
td{{height:28px}}</style>
<h1>Emergency desks to phone</h1>
<p>"Hello, I'm a student mapping emergency care for road crash victims. It takes two minutes."
Write yes, no or unknown. Never guess. Then type the answers, your initials and the date into
hospitals.csv. If they are busy with a patient, hang up and try later.</p>
<table><tr><th>id</th><th>Hospital</th><th>Phone</th><th>km</th>{heads}<th>By, date</th></tr>
{''.join(body)}</table>"""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(page, encoding="utf-8")
