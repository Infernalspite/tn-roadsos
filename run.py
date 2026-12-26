#!/usr/bin/env python
"""TN RoadSOS, one entry point. See README.md.

    python run.py all --data data/sample     (works offline, sample data is SYNTHETIC)
"""
import argparse
import getpass
import json
import socket
import sys
import time
from collections import Counter
from datetime import date
from pathlib import Path

from firstdoor import (auth, cards, data, evaluate, fetch, live, mapview, public, region,
                       routing, score, store, surveypage, tables, travel, validate)

ROOT = Path(__file__).resolve().parent


def fill(table, ds, grid):
    """Estimates for every pair any command or screen can ask about."""
    travel.fill_estimates(table, ds.stands, ds.routable, grid)
    travel.fill_estimates(table, ds.cameras, ds.routable)
    travel.fill_estimates(table, ds.ambulances, ds.sites)


def prepare(args):
    """Data, config and travel times (cached, with estimates for anything missing)."""
    folder = Path(args.data)
    ds = data.load_dataset(folder)
    cfg = data.load_config(folder, ROOT, args.as_of)
    table = travel.TravelTable.load(folder / "travel_times.json")
    grid = travel.grid_points(cfg)
    fill(table, ds, grid)
    if args.public:
        ds, table = public.anonymise(ds, cfg, table)
    return ds, cfg, table, grid


def warn(ds, cfg):
    lost = [h.id for h in ds.hospitals if h.lat is None or h.lon is None]
    if lost:
        print(f"WARNING: no coordinates, so never recommended: {', '.join(lost)}")
    if cfg.center_lat is not None and cfg.center_lon is not None:
        far = [p.id for p in [*ds.routable, *ds.stands]
               if travel.haversine_km(cfg.center_lat, cfg.center_lon, p.lat, p.lon)
               > 3 * cfg.radius_km]
        if far:
            print(f"WARNING: far outside the area, check lat and lon: {', '.join(far)}")
    ahead = [h.id for h in ds.hospitals if h.checked_on and h.checked_on > cfg.as_of]
    if ahead:
        print(f"WARNING: checked_on is after config as_of ({cfg.as_of}): {', '.join(ahead)}")
    if ds.synthetic:
        print("NOTE: SYNTHETIC data. Nothing produced from it is a finding.")


def cmd_fetch(args):
    folder = Path(args.data)
    cfg = data.load_config(folder, ROOT, args.as_of)
    path = folder / "hospitals.csv"
    new = fetch.merge(path, fetch.parse(fetch.download(cfg), cfg))
    everything = data.load_hospitals(path)
    fetch.write_call_list(Path(args.out) / "call_list.html", everything, cfg)
    print(f"added {len(new)} hospitals; {len(everything)} in {path}")
    print(f"phone sheet: {Path(args.out) / 'call_list.html'}")
    print("OpenStreetMap misses some: add those by hand with ids H01, H02...")


def cmd_times(args):
    ds, cfg, table, grid = prepare(args)
    if not ds.routable:
        raise data.DataError("no hospitals with coordinates. Run 'fetch' or add them by hand.")
    failed = 0
    if not args.offline:
        print("asking the OSRM demo server, one request a second...")
        failed = travel.fetch_times(table, ds.stands, ds.routable, grid, say=print)
        if ds.cameras:
            failed += travel.fetch_times(table, ds.cameras, ds.routable, say=print)
        if ds.ambulances:
            failed += travel.fetch_times(table, ds.ambulances, ds.sites, say=print)
    path = Path(args.data) / "travel_times.json"
    table.save(path)
    pairs = [entry for row in table.times.values() for entry in row.values()]
    estimated = sum(1 for entry in pairs if entry[2] == "estimate")
    print(f"{len(pairs) - estimated} routed and {estimated} estimated times saved to {path}")
    if failed:
        print(f"WARNING: {failed} requests failed. Run 'times' again when online.")


def build(args, ds, cfg, table, grid):
    warn(ds, cfg)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "tables.html").write_text(
        tables.page(ds.stands, ds.hospitals, table, cfg, ds.synthetic), encoding="utf-8")
    if ds.stands:
        (out / "sensitivity.md").write_text(
            tables.sensitivity(ds.stands, ds.hospitals, table, cfg, ds.synthetic),
            encoding="utf-8")
    print(f"tables: {out / 'tables.html'} and sensitivity.md")
    if grid and ds.routable:
        result = mapview.analyse(grid, ds.routable, table, cfg)
        note = mapview.estimate_note(table, [g[0] for g in grid], ds.routable)
        (out / "map.svg").write_text(
            mapview.svg(result, grid, ds.routable, ds.stands, cfg, ds.synthetic, note),
            encoding="utf-8")
        # Zoom is capped on anonymised maps so the base map cannot show hospital names.
        (out / "map.html").write_text(
            mapview.html(result, grid, ds.routable, ds.stands, cfg, ds.synthetic,
                         13 if args.public else 18, note), encoding="utf-8")
        (out / "map.md").write_text(mapview.summary(result, ds.synthetic), encoding="utf-8")
        print(f"map: {out / 'map.svg'}, map.html and map.md")
    else:
        print("no map: set center_lat and center_lon in config.json and add hospitals")
    if not ds.stands:
        print("no stands in stands.csv: no cards")
        return
    strings = cards.load_strings(ROOT, cfg.language)
    for old in [*out.glob("cards/*.html"), *out.glob("cards/*.pdf")]:
        try:
            old.unlink()
        except PermissionError:
            raise data.DataError(f"cannot replace {old}. Close it and run again.")
    surveypage.build_survey(out / "survey.html", ROOT / "app" / "survey_template.html",
                            ds.stands, ds.hospitals, strings["scenarios"], ds.synthetic)
    print(f"survey page: {out / 'survey.html'}")
    edge = None if args.no_pdf else cards.find_edge()
    made, pdfs = cards.build_cards(ds.stands, ds.routable, table, cfg, strings, out / "cards",
                                   ds.synthetic, edge)
    print(f"cards for {made} stands ({pdfs} PDFs) in {out / 'cards'}")
    if pdfs < made and not args.no_pdf:
        print("No PDF for some: open the HTML and print on A4, no margins, background graphics on.")


def cmd_build(args):
    build(args, *prepare(args))


def save_report(args, name, text):
    path = Path(args.out) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"report: {path}")


def cmd_score(args):
    ds, cfg, table, _ = prepare(args)
    if ds.survey and not ds.stands:
        raise data.DataError("there are survey answers but no stands.csv rows")
    stands = {s.id: s.name for s in ds.stands}
    save_report(args, "results.md",
                score.report(ds.survey, stands, ds.hospitals, table, cfg, ds.synthetic))
    others = sorted({r.get("other_name", "") for r in ds.survey
                     if r.get("named_hospital_id") == "other"} - {""})
    if others:
        print("named as 'other': add to hospitals.csv, phone, then put the id in survey.csv:")
        for name in others:
            print(f"  {name}")


def cmd_validate(args):
    ds, cfg, table, _ = prepare(args)
    save_report(args, "validation.md", validate.report(ds.drives, table, ds.synthetic))


def lan_address():
    """This computer's address on the local network. No packet is sent."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("10.255.255.255", 1))
            return probe.getsockname()[0]
        except OSError:
            return "<this computer's address>"


def load_detector(model_path):
    """The model, or a DataError saying what is missing."""
    try:
        from firstdoor.detect import model, video  # noqa: F401  (video needs OpenCV)
        return model.Yolox(model_path)
    except (ImportError, FileNotFoundError) as err:
        raise data.DataError(f"the detector is not available: {err}. See README, 'Camera "
                             "detector'.")


def make_feeds(cameras, app, model_path, fps):
    """Camera feeds for the control room, or None with the reason printed."""
    if not any(c.video for c in cameras):
        return None
    try:
        detector = load_detector(model_path)
    except data.DataError as err:
        print(f"NOTE: {err}")
        return None
    from firstdoor.detect import feeds
    return feeds.Feeds(ROOT, cameras, lambda: detector, app.camera_alert, fps=fps)


def cmd_region(args):
    """Fetch Tamil Nadu once, so that the dashboards work with no internet."""
    def ask(name):
        print(f"asking OpenStreetMap for {name}...", flush=True)
        answer = region.download(name)
        time.sleep(5)
        return answer

    folder, today = Path(args.area), date.today().isoformat()
    wanted = args.only.split(",") if args.only else ["places", "outline", "districts",
                                                    "localities", "roads"]
    old = region.load(folder) if (folder / "places.json").is_file() else None
    places, outline = old.places if old else [], old.outline if old else []
    lines = old.roads if old else []
    if "places" in wanted:
        places = region.parse_places(ask("places"))
    if "outline" in wanted:
        outline = region.parse_outline(ask("outline"))
    if not places or not outline:
        raise data.DataError("OpenStreetMap sent nothing usable. Wait a minute and run again.")
    region.save(folder, places, outline, lines, today)
    units = region.ambulance_bases(places)
    data.write_rows(folder / "ambulances.csv", data.AMBULANCE_COLUMNS,
                    [vars(unit) for unit in units])
    if not (folder / "cameras.csv").exists():
        data.write_rows(folder / "cameras.csv", data.CAMERA_COLUMNS, [{
            "id": "C01", "name": "Practice camera, Guindy (position made up)",
            "lat": 13.0067, "lon": 80.2206, "landmark": "", "video": "videos/vtest.avi"}])
    if "districts" in wanted:
        region.save_layer(folder, "districts",
                          region.parse_districts(ask("districts"), outline), today)
    if "localities" in wanted:
        region.save_layer(folder, "localities", region.parse_localities(ask("localities")), today)
    if "roads" in wanted:
        ways, missed = {}, False  # by id: a road crossing two bands comes back twice
        for name in region.ROAD_QUERIES:
            try:  # roads are the big, slow part, and the dashboards work without them
                ways.update({way["id"]: way for way in ask(name)["elements"]})
            except data.DataError as err:
                print(f"WARNING: some roads are missing from the map ({err})")
                missed = True
        answer = {"elements": list(ways.values())}
        if missed and lines:
            print("kept the roads already on disk: run again for a complete set")
        elif ways:
            region.save(folder, places, outline, region.parse_roads(answer), today)
        named = region.parse_named_roads(answer)
        if not missed or len(named) > len(old.named_roads if old else []):
            region.save_layer(folder, "named_roads", named, today)
    found = region.load(folder)
    kinds = Counter(p["kind"] for p in found.places)
    print(", ".join(f"{n} {kind}" for kind, n in kinds.most_common()))
    print(f"{len(found.districts)} districts, {len(found.localities)} villages and areas, "
          f"{len(found.named_roads)} named road pieces")
    print(f"saved in {folder}")


def built_web(root):
    """The React app's build folder, when it has been built (see README)."""
    folder = root / "web" / "dist"
    return folder if (folder / "index.html").is_file() else None


def cmd_live(args):
    area_folder = Path(args.area)
    shapes = region.load(area_folder)
    cfg = data.load_config(Path(args.data), ROOT, args.as_of)
    if not args.as_of:
        cfg.as_of = date.today()  # a control room judges a check's age from today
    checked = [h for h in data.load_hospitals(Path(args.data) / "hospitals.csv") if h.checked_on]
    cameras = data.load_cameras(area_folder / "cameras.csv")
    app = live.App(ROOT, shapes, checked, cfg,
                   data.load_ambulances(area_folder / "ambulances.csv"), cameras, args.state,
                   lan=args.lan, web=None if args.classic else built_web(ROOT),
                   router=routing.Router(None if args.offline else routing.http_get))
    first_login = app.auth.first_run(Path(args.state))
    print(f"{sum(p['kind'] == 'hospital' for p in shapes.places)} hospitals on the map, "
          f"{len(checked)} checked by phone")
    app.feeds = make_feeds(cameras, app, args.model, args.fps)
    try:
        server = live.serve(app, "0.0.0.0" if args.lan else "127.0.0.1", args.port)
    except OSError as err:
        raise data.DataError(f"cannot open port {args.port} ({err}). Try --port 8001.")
    base = f"http://127.0.0.1:{server.server_address[1]}"
    print("screens: " + ("the new app (web/dist)" if app.web else
                         "classic; build web/ for the new app (see README)"))
    print(f"public screen (no login): {base}/")
    print(f"control room (login):     {base}/control")
    print(f"hospital desk (login):    {base}/hospital")
    if first_login:
        print(f"first login written to:   {first_login}")
    print("road times: " + ("estimates only (--offline)" if args.offline else
                            "OSRM, straight-line estimates when it cannot be reached"))
    if args.lan:
        print(f"phones on the same hotspot: http://{lan_address()}:{server.server_address[1]}/")
    print("The ambulance fleet and hospital replies are SIMULATED. Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if app.feeds:
            app.feeds.stop_all()
        server.server_close()
        app.store.close()


def cmd_user(args):
    """Add a login. The password is typed, never put on the command line."""
    if not args.name or not args.role:
        raise data.DataError("say who: --name NAME --role state|district|dispatcher|hospital")
    db = store.Store(Path(args.state) / "roadsos.db")
    try:
        password = getpass.getpass(f"password for {args.name} (8 or more): ")
        auth.Auth(db).create(args.name, password, args.role, args.district, args.hospital)
    finally:
        db.close()
    print(f"added the {args.role} login '{args.name}'")


def thresholds_from(path):
    if not path:
        return None
    from firstdoor.detect.crash import Thresholds
    try:
        return Thresholds(**json.loads(data.read_text(path)))
    except (OSError, ValueError, TypeError) as err:
        raise data.DataError(f"{path}: {err}")


def cmd_evaluate(args):
    listing = Path(args.clips)
    clips = evaluate.load_clips(listing) if listing.exists() else []
    results = {}
    if clips:
        detector = load_detector(args.model)
        from firstdoor.detect import video
        thresholds = thresholds_from(args.thresholds)
        for row in clips:
            print(f"watching {row['file']}...")
            try:
                results[row["file"]] = video.analyse(listing.parent / row["file"], detector,
                                                     thresholds, args.fps)
            except ValueError as err:
                raise data.DataError(str(err))
    save_report(args, "measurements.md",
                evaluate.detector_report(evaluate.score(clips, results), args.fps))


def cmd_all(args):
    ds, cfg, table, _ = prepare(args)
    pairs = [entry for row in table.times.values() for entry in row.values()]
    estimated = sum(1 for entry in pairs if entry[2] == "estimate")
    print(f"travel times: {len(pairs) - estimated} routed, {estimated} straight-line estimates")
    cmd_build(args)
    cmd_score(args)
    cmd_validate(args)


def cmd_export_public(args):
    target = Path(args.to or ROOT / "data_public")
    public.export_public(ROOT, args.data, target)
    print(f"public copy (hospitals as A, B, C) in {target}")


def cmd_zip(args):
    target = public.make_zip(ROOT, args.data, args.to or ROOT / "dist" / "TN_RoadSOS_PoC.zip")
    print(f"submission ZIP: {target}")


COMMANDS = {
    "fetch": (cmd_fetch, "add hospitals from OpenStreetMap (never edits existing rows)"),
    "times": (cmd_times, "travel times from OSRM, cached"),
    "build": (cmd_build, "cards, survey page, map and tables"),
    "score": (cmd_score, "survey answers to results.md"),
    "validate": (cmd_validate, "modelled against real ride times"),
    "all": (cmd_all, "build, score and validate from cached times, offline"),
    "export-public": (cmd_export_public, "data_public/ with hospitals as A, B, C"),
    "zip": (cmd_zip, "the submission ZIP, checked for names and phone numbers"),
    "region": (cmd_region, "fetch the Tamil Nadu map and places from OpenStreetMap"),
    "live": (cmd_live, "the public screen, control room and hospital desks"),
    "user": (cmd_user, "add a login for the control room or a hospital desk"),
    "evaluate": (cmd_evaluate, "the detector on labelled clips"),
}


def rate(text):
    value = float(text)
    if not 1 <= value <= 30:
        raise argparse.ArgumentTypeError("choose between 1 and 30")
    return value


def parser():
    top = argparse.ArgumentParser(prog="run.py", description="TN RoadSOS")
    sub = top.add_subparsers(dest="command", required=True)
    for name, (handler, text) in COMMANDS.items():
        p = sub.add_parser(name, help=text)
        p.set_defaults(handler=handler, public=False, offline=False, no_pdf=False)
        p.add_argument("--data", default=str(ROOT / "data"), help="data folder")
        p.add_argument("--out", default=str(ROOT / "out"), help="output folder")
        p.add_argument("--as-of", help="build date, to see old checks drop off")
        if name in ("build", "score", "validate", "all", "live"):
            p.add_argument("--public", action="store_true", help="hospitals as A, B, C")
        if name in ("build", "all"):
            p.add_argument("--no-pdf", action="store_true", help="HTML cards only")
        if name in ("export-public", "zip"):
            p.add_argument("--to", help="where to write it")
        if name in ("live", "evaluate"):
            p.add_argument("--model", default=str(ROOT / "models" / "yolox_s.onnx"))
        if name in ("live", "evaluate", "user"):
            p.add_argument("--state", default=str(ROOT / "out" / "live"),
                           help="where incidents, logins and refusals are kept")
        if name == "user":
            p.add_argument("--name", help="sign-in name")
            p.add_argument("--role", choices=auth.ROLES)
            p.add_argument("--district", default="", help="for a district controller")
            p.add_argument("--hospital", default="", help="hospital id, for a hospital desk")
        if name in ("live", "evaluate"):
            p.add_argument("--fps", type=rate, default=5,
                           help="video frames analysed each second (more needs a faster computer)")
        if name == "evaluate":
            p.add_argument("--clips", default=str(ROOT / "videos" / "clips.csv"))
            p.add_argument("--thresholds", help="JSON file that overrides the crash rule's numbers")
        if name in ("live", "region"):
            p.add_argument("--area", default=str(ROOT / "data" / "tamilnadu"),
                           help="Tamil Nadu map data")
        if name == "region":
            p.add_argument("--only", help="comma list: places,outline,districts,localities,roads")
        if name == "live":
            p.add_argument("--port", type=int, default=8000)
            p.add_argument("--lan", action="store_true", help="let phones on the hotspot in")
            p.add_argument("--offline", action="store_true",
                           help="never ask the road router, use estimates")
            p.add_argument("--classic", action="store_true",
                           help="the plain HTML screens instead of the new app")
        if name == "times":
            p.add_argument("--offline", action="store_true", help="estimates only")
    return top


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        args.handler(args)
    except (data.DataError, auth.AuthError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
