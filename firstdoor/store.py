"""The database: SQLite, in one file beside the other run data.

Emergency contacts are deliberately not here: they stay on the person's own phone.
"""
import json
import sqlite3
import threading
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY, role TEXT, district TEXT,
  hospital_id TEXT, salt BLOB, hash BLOB, created REAL);
CREATE TABLE IF NOT EXISTS hospitals(id TEXT PRIMARY KEY, name TEXT, ta TEXT, district TEXT,
  lat REAL, lon REAL, phone TEXT, address TEXT, flags TEXT);
CREATE TABLE IF NOT EXISTS police_stations(id TEXT PRIMARY KEY, name TEXT, district TEXT,
  lat REAL, lon REAL, phone TEXT);
CREATE TABLE IF NOT EXISTS fire_stations(id TEXT PRIMARY KEY, name TEXT, district TEXT,
  lat REAL, lon REAL, phone TEXT);
CREATE TABLE IF NOT EXISTS ambulances(id TEXT PRIMARY KEY, name TEXT, kind TEXT, lat REAL,
  lon REAL, simulated INTEGER);
CREATE TABLE IF NOT EXISTS cctv_cameras(id TEXT PRIMARY KEY, name TEXT, lat REAL, lon REAL,
  video TEXT);
CREATE TABLE IF NOT EXISTS capability_checks(n INTEGER PRIMARY KEY, hospital_id TEXT,
  checked_on TEXT, checked_by TEXT, caps TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS accidents(id TEXT PRIMARY KEY, lat REAL, lon REAL, district TEXT,
  road TEXT, created REAL, source TEXT, priority TEXT, category TEXT, status TEXT);
CREATE TABLE IF NOT EXISTS incident_reports(incident_id TEXT, n INTEGER, time REAL, source TEXT,
  details TEXT, PRIMARY KEY(incident_id, n));
CREATE TABLE IF NOT EXISTS hospital_responses(incident_id TEXT, n INTEGER, hospital_id TEXT,
  response TEXT, why TEXT, PRIMARY KEY(incident_id, n));
CREATE TABLE IF NOT EXISTS dispatch_records(incident_id TEXT PRIMARY KEY, ambulance_id TEXT,
  dispatch_time REAL, arrival_time REAL);
CREATE TABLE IF NOT EXISTS drill_answers(n INTEGER PRIMARY KEY, time REAL, category TEXT,
  district TEXT, chosen TEXT, correct INTEGER, basis TEXT);
CREATE TABLE IF NOT EXISTS audit(n INTEGER PRIMARY KEY, time REAL, username TEXT, action TEXT,
  detail TEXT);
"""
INCIDENT_TABLES = ("accidents", "incident_reports", "hospital_responses", "dispatch_records")
PLACE_TABLES = {"hospital": "hospitals", "police": "police_stations", "fire": "fire_stations"}


class Store:
    def __init__(self, path, clock=time.time):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.clock = clock
        self.lock = threading.RLock()
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def _run(self, sql, *values):
        with self.lock, self.db:
            return self.db.execute(sql, values).fetchall()

    def count(self, table):
        if table not in SCHEMA:
            raise ValueError(f"no table {table}")
        return self._run(f"SELECT COUNT(*) FROM {table}")[0][0]

    def close(self):
        self.db.close()

    # -- reference data ----------------------------------------------------

    def replace_places(self, places):
        with self.lock, self.db:
            for table in PLACE_TABLES.values():
                self.db.execute(f"DELETE FROM {table}")
            for p in places:
                table = PLACE_TABLES.get(p["kind"])
                if table == "hospitals":
                    self.db.execute(
                        "INSERT OR REPLACE INTO hospitals VALUES(?,?,?,?,?,?,?,?,?)",
                        (p["id"], p["name"], p["ta"], p.get("district", ""), p["lat"], p["lon"],
                         p["phone"], p.get("address", ""), " ".join(p["flags"])))
                elif table:
                    self.db.execute(f"INSERT OR REPLACE INTO {table} VALUES(?,?,?,?,?,?)",
                                    (p["id"], p["name"], p.get("district", ""), p["lat"],
                                     p["lon"], p["phone"]))

    def replace_fleet(self, ambulances, cameras):
        with self.lock, self.db:
            self.db.execute("DELETE FROM ambulances")
            self.db.execute("DELETE FROM cctv_cameras")
            self.db.executemany("INSERT OR REPLACE INTO ambulances VALUES(?,?,?,?,?,1)",
                                [(a.id, a.name, a.kind, a.lat, a.lon) for a in ambulances])
            self.db.executemany("INSERT OR REPLACE INTO cctv_cameras VALUES(?,?,?,?,?)",
                                [(c.id, c.name, c.lat, c.lon, c.video) for c in cameras])

    # -- incidents ---------------------------------------------------------

    def save_incident(self, i):
        events = i.get("events", [])
        responses = [(r["id"], "unable", r.get("why", "")) for r in i.get("refused", [])]
        if i.get("asking"):
            answered = i["status"] in ("accepted", "arrived")
            responses.append((i["asking"]["id"], "accepted" if answered else "waiting", ""))
        arrived = next((e["t"] for e in events if e["what"] == "arrived"), None)
        sent = next((e["t"] for e in events if e["what"] == "ambulance"), None)
        with self.lock, self.db:
            db = self.db
            db.execute("INSERT OR REPLACE INTO accidents VALUES(?,?,?,?,?,?,?,?,?,?)",
                       (i["id"], i.get("lat"), i.get("lon"), i.get("district", ""),
                        i.get("road", ""), events[0]["t"] if events else self.clock(),
                        i["source"], i.get("priority", ""), i.get("category"), i["status"]))
            db.execute("DELETE FROM incident_reports WHERE incident_id=?", (i["id"],))
            db.executemany("INSERT INTO incident_reports VALUES(?,?,?,?,?)",
                           [(i["id"], n, r["t"], r["source"], json.dumps(r, ensure_ascii=False))
                            for n, r in enumerate(i.get("reports", []))])
            db.execute("DELETE FROM hospital_responses WHERE incident_id=?", (i["id"],))
            db.executemany("INSERT INTO hospital_responses VALUES(?,?,?,?,?)",
                           [(i["id"], n, *r) for n, r in enumerate(responses)])
            if i.get("ambulance"):
                db.execute("INSERT OR REPLACE INTO dispatch_records VALUES(?,?,?,?)",
                           (i["id"], i["ambulance"]["id"], sent, arrived))

    def clear_incidents(self):
        with self.lock, self.db:
            for table in INCIDENT_TABLES:
                self.db.execute(f"DELETE FROM {table}")

    # -- phone checks ------------------------------------------------------

    def add_check(self, hospital_id, caps, by, checked_on, note):
        self._run("INSERT INTO capability_checks(hospital_id, checked_on, checked_by, caps, note) "
                  "VALUES(?,?,?,?,?)", hospital_id, checked_on, by, json.dumps(caps), note)

    def checks(self):
        """hospital id -> its latest check."""
        rows = self._run("SELECT * FROM capability_checks ORDER BY checked_on, n")
        return {r["hospital_id"]: {**dict(r), "caps": json.loads(r["caps"])} for r in rows}

    # -- people ------------------------------------------------------------

    def add_user(self, username, role, district, hospital_id, salt, digest):
        self._run("INSERT INTO users VALUES(?,?,?,?,?,?,?)", username, role, district,
                  hospital_id, salt, digest, self.clock())

    def user(self, username):
        rows = self._run("SELECT * FROM users WHERE username=?", username)
        return dict(rows[0]) if rows else None

    def users(self):
        return [dict(r) for r in self._run(
            "SELECT username, role, district, hospital_id FROM users ORDER BY username")]

    # -- drill and audit ---------------------------------------------------

    def add_drill(self, category, district, chosen, correct, basis):
        self._run("INSERT INTO drill_answers(time, category, district, chosen, correct, basis) "
                  "VALUES(?,?,?,?,?,?)", self.clock(), category, district, chosen, int(correct),
                  basis)

    def drill_answers(self):
        return [dict(r) for r in self._run("SELECT * FROM drill_answers")]

    def audit(self, username, action, detail=""):
        self._run("INSERT INTO audit(time, username, action, detail) VALUES(?,?,?,?)",
                  self.clock(), username, action, detail[:200])

    def audit_log(self, limit=100):
        return [dict(r) for r in self._run("SELECT * FROM audit ORDER BY n DESC LIMIT ?", limit)]
