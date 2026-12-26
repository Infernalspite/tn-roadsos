"""Public copies: hospitals as A, B, C, and a ZIP that is checked before it is written."""
import contextlib
import io
import json
import re
import shutil
import tempfile
import zipfile
from dataclasses import asdict, replace
from pathlib import Path

from firstdoor import data, mapview, travel

_PAGE_ID = re.compile(r"(?:[a-z0-9]{1,4}|SYNTHETIC)-\d{3,}-[123]")
_VEHICLES = {"two-wheeler", "bike", "scooter", "car", "auto", "auto-rickshaw", "taxi"}


def anonymise(ds, cfg, table):
    """(dataset, travel table) with no hospital name, id, phone or landmark.

    The table must already hold every needed pair, so the public copy gives the
    same numbers although its coordinates are rounded.
    """
    label = mapview.letters(ds.hospitals)
    synthetic = ds.synthetic
    mark = data.SYNTHETIC if synthetic else ""
    stand_ids = {s.id for s in ds.stands}
    site_ids = stand_ids | {c.id for c in ds.cameras}
    clash = site_ids & set(label.values())
    if clash:
        raise data.DataError(f"stand id {min(clash)} clashes with a public hospital letter")

    def rounded(value):
        return None if value is None else round(value, 2)

    hospitals = [replace(h, id=label[h.id], name=f"Hospital {label[h.id]}", lat=rounded(h.lat),
                         lon=rounded(h.lon), phone="", landmark="", source=mark, checked_by="")
                 for h in ds.hospitals]
    # Stand names often quote a hospital ("Govt Hospital stand"), so they are numbered too.
    stands = [replace(s, name=f"Stand {n}", lat=rounded(s.lat), lon=rounded(s.lon), landmark="")
              for n, s in enumerate(ds.stands, 1)]

    cameras = [replace(c, name=f"Camera {n}", lat=rounded(c.lat), lon=rounded(c.lon),
                       landmark="") for n, c in enumerate(ds.cameras, 1)]
    ambulances = [replace(a, name=f"Ambulance {n}", lat=rounded(a.lat), lon=rounded(a.lon))
                  for n, a in enumerate(ds.ambulances, 1)]

    survey = []
    for n, row in enumerate(ds.survey, 1):
        clean = {c: row.get(c, "") for c in data.SURVEY_COLUMNS}
        if clean["named_hospital_id"] not in ("", "dont_know", "other"):
            clean["named_hospital_id"] = label.get(clean["named_hospital_id"], "other")
        if not _PAGE_ID.fullmatch(clean["response_id"]):
            clean["response_id"] = f"P{n:04d}"
        clean["other_name"], clean["notes"] = "", mark
        survey.append(clean)

    def end(pid):
        return label.get(pid, pid if pid in stand_ids else "unknown")

    drives = []
    for n, row in enumerate(ds.drives, 1):
        clean = {c: row.get(c, "") for c in data.DRIVE_COLUMNS}
        clean["route_id"] = f"{mark}-R{n}" if mark else f"R{n}"
        clean["from_id"], clean["to_id"] = end(clean["from_id"]), end(clean["to_id"])
        if clean["vehicle"].lower() not in _VEHICLES:
            clean["vehicle"] = ""
        drives.append(clean)

    fresh = travel.TravelTable()
    grid = travel.grid_points(cfg)
    origins = site_ids | set(label) | {g[0] for g in grid} | {a.id for a in ds.ambulances}
    for origin, row in table.times.items():
        if origin not in origins:
            continue  # a cached time for something since removed
        for destination, entry in row.items():
            if destination in label or destination in site_ids:
                there = label.get(destination, destination)
                fresh.times.setdefault(label.get(origin, origin), {})[there] = entry
    for pid, lat, lon in grid:
        fresh.set_point(pid, lat, lon)
    for place in [*stands, *hospitals, *cameras, *ambulances]:
        if place.lat is not None and place.lon is not None:
            fresh.set_point(place.id, place.lat, place.lon)
    return data.Dataset(ds.folder, hospitals, stands, survey, drives, cameras, ambulances), fresh


def export_public(root, folder, target):
    folder, target = Path(folder), Path(target)
    if folder.resolve() == target.resolve():
        raise data.DataError("the public copy must go to a different folder")
    ds = data.load_dataset(folder)
    cfg = data.load_config(folder, root)
    table = travel.TravelTable.load(folder / "travel_times.json")
    travel.fill_estimates(table, ds.stands, ds.routable, travel.grid_points(cfg))
    travel.fill_estimates(table, ds.cameras, ds.routable)
    travel.fill_estimates(table, ds.ambulances, ds.sites)
    public, times = anonymise(ds, cfg, table)
    data.write_rows(target / "hospitals.csv", data.HOSPITAL_COLUMNS,
                    [data.hospital_row(h) for h in public.hospitals])
    data.write_rows(target / "stands.csv", data.STAND_COLUMNS, [asdict(s) for s in public.stands])
    data.write_rows(target / "survey.csv", data.SURVEY_COLUMNS, public.survey)
    data.write_rows(target / "drive_times.csv", data.DRIVE_COLUMNS, public.drives)
    # A video's file name can say where the camera is, so it stays behind.
    data.write_rows(target / "cameras.csv", data.CAMERA_COLUMNS,
                    [{**asdict(c), "video": ""} for c in public.cameras])
    data.write_rows(target / "ambulances.csv", data.AMBULANCE_COLUMNS,
                    [asdict(a) for a in public.ambulances])
    times.save(target / "travel_times.json")
    settings = asdict(cfg)
    settings["as_of"] = cfg.as_of.isoformat()
    (target / "config.json").write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")


def _keep(found):
    return {s for s in found if len(s) >= 6 and data.SYNTHETIC not in s}


def _secrets(hospitals):
    """(never allowed anywhere, not allowed in data or generated files)."""
    found = set()
    for h in hospitals:
        found.update((h.name, h.phone))
        if h.id.startswith("osm-"):
            found.add(h.id)
    # A landmark like "near bus stand" is also ordinary prose in the documents.
    return _keep(found), _keep({h.landmark for h in hospitals})


def check_leaks(folder, hospitals):
    """Stop if a real name, phone, landmark or OSM id is in anything about to be shared."""
    folder, (everywhere, in_outputs) = Path(folder), _secrets(hospitals)
    code = ("firstdoor/", "tests/", "app/", "web/", "deploy/", "strings/", "data/sample/")
    hits = []
    for path in sorted(folder.rglob("*")):
        name = path.relative_to(folder).as_posix()
        if not path.is_file() or name.startswith(code) or path.suffix == ".pdf":
            continue
        if path.suffix == ".docx":
            with zipfile.ZipFile(path) as doc:
                text = re.sub(r"<[^>]+>", "", doc.read("word/document.xml").decode("utf-8"))
        else:
            text = path.read_bytes().decode("utf-8", "replace")
        secrets = set(everywhere)
        if name.startswith(("data_public/", "out/", "data/")):
            secrets |= in_outputs
        hits += [f"{name}: {s}" for s in sorted(secrets) if s in text]
    if hits:
        raise data.DataError("not zipped, these would be shared:\n  " + "\n  ".join(hits[:20]))


def make_zip(root, folder, target, pdf=True):
    """The submission ZIP: code, sample data, public data and public outputs only."""
    import run  # the same commands a reviewer would use

    root, folder, target = Path(root), Path(folder), Path(target)
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        for name in ("run.py", "README.md", "CREDITS.md", "LICENSE", "config.example.json",
                     "requirements-detector.txt", "RESQNET_Theme3_Ideation.md"):
            if (root / name).exists():
                shutil.copy2(root / name, stage / name)
        skip = shutil.ignore_patterns("__pycache__", "*.pyc", "~$*", "node_modules", "*.tsbuildinfo")
        for name in ("firstdoor", "app", "web", "deploy", "strings", "tests", "docs", "submission",
                     "data/sample", "data/tamilnadu"):
            if (root / name).is_dir():
                shutil.copytree(root / name, stage / name, ignore=skip)
        for name, columns in (("hospitals", data.HOSPITAL_COLUMNS),
                              ("stands", data.STAND_COLUMNS),
                              ("survey", data.SURVEY_COLUMNS),
                              ("drive_times", data.DRIVE_COLUMNS),
                              ("cameras", data.CAMERA_COLUMNS),
                              ("ambulances", data.AMBULANCE_COLUMNS)):
            data.write_rows(stage / "data" / f"{name}.csv", columns, [])

        ds = data.load_dataset(folder)
        real = bool(ds.hospitals) and not ds.synthetic
        if real:
            export_public(root, folder, stage / "data_public")
            source = stage / "data_public"
        else:
            print("WARNING: no real hospital data, so the ZIP holds the SYNTHETIC sample only")
            source = stage / "data" / "sample"
        command = ["all", "--data", str(source), "--out", str(stage / "out")]
        log = io.StringIO()
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            failed = run.main(command + ([] if pdf else ["--no-pdf"]))
        if failed:
            raise data.DataError(f"could not build the public outputs:\n{log.getvalue()}")
        if real:
            check_leaks(stage, ds.hospitals)

        target.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
            for path in sorted(stage.rglob("*")):
                if path.is_file():
                    z.write(path, path.relative_to(stage).as_posix())
    return target
