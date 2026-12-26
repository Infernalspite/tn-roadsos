"""TN RoadSOS as one Vercel function: the server of `run.py live`, for a public demo.

The database is in the function's temporary folder, so it is lost when the host recycles
it. Staff can sign in with the demo accounts bundle.py copies from out/demo, or with
ROADSOS_CONTROL_PASSWORD if that is set on the Vercel project.
Ambulances are SIMULATED and no real service is told anything.
"""
import json
import os
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # the bundle made by deploy/bundle.py
sys.path.insert(0, str(ROOT))

if hasattr(time, "tzset"):  # the host runs on UTC; day and night rosters follow India
    os.environ["TZ"] = "IST-5:30"
    time.tzset()

from firstdoor import auth, data, hosted, live, region, routing  # noqa: E402


def build():
    area = ROOT / "data" / "tamilnadu"
    shapes = region.load(area)
    cfg = data.load_config(ROOT / "data", ROOT)
    cfg.as_of = date.today()
    checked = [h for h in data.load_hospitals(ROOT / "data" / "hospitals.csv") if h.checked_on]
    app = live.App(ROOT, shapes, checked, cfg, data.load_ambulances(area / "ambulances.csv"),
                   data.load_cameras(area / "cameras.csv"),
                   Path(tempfile.gettempdir()) / "roadsos", web=ROOT / "web" / "dist",
                   router=routing.Router(routing.http_get))
    logins = ROOT / "demo_logins.json"  # written by deploy/bundle.py, never committed
    if logins.is_file():
        hosted.use_demo_logins(app, json.loads(logins.read_text(encoding="utf-8")))
    password = os.environ.get("ROADSOS_CONTROL_PASSWORD", "")
    if password and not app.store.user("control"):
        try:
            app.auth.create("control", password, "state")
        except auth.AuthError as err:  # a short password must not take the public side down
            print(f"ROADSOS_CONTROL_PASSWORD not used: {err}")
    return app


app = hosted.asgi_for(build())
