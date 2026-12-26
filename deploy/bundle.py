"""Put what the public demo needs, and nothing else, into out/vercel.

Only the names below are copied, so logins, databases and local settings in this folder
are never uploaded. Build the screens first: npm --prefix web run build
"""
import json
import secrets
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out" / "vercel"
FOLDERS = ("firstdoor", "strings", "app", "web/dist", "data/tamilnadu")
FILES = {"config.example.json": "config.example.json",
         "data/hospitals.csv": "data/hospitals.csv",
         "deploy/api/index.py": "api/index.py",
         "deploy/vercel.json": "vercel.json"}


def add_demo_logins(database, target):
    """Copy the laptop demo's four accounts, as salted hashes only. No demo, no staff sign-in."""
    target.unlink(missing_ok=True)
    if not database.is_file():
        return
    db = sqlite3.connect(f"file:{database.as_posix()}?mode=ro", uri=True)
    rows = db.execute("SELECT username, role, district, hospital_id, salt, hash FROM users "
                      "WHERE username IN ('control', 'dispatcher', 'district', 'hospital')").fetchall()
    db.close()
    users = [[*row[:4], row[4].hex(), row[5].hex()] for row in rows]
    target.write_text(json.dumps({"secret": secrets.token_hex(32), "users": users}), encoding="utf-8")
    print(f"{len(users)} demo logins included, as hashes")


def main():
    if not (ROOT / "web" / "dist" / "index.html").is_file():
        sys.exit("web/dist is missing. Run: npm --prefix web run build")
    # Replace what an earlier run copied; keep .vercel, which links the folder to a project.
    for name in ("firstdoor", "strings", "app", "web", "data", "api", "public"):
        shutil.rmtree(OUT / name, ignore_errors=True)
    for name in FOLDERS:
        shutil.copytree(ROOT / name, OUT / name,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "~$*"))
    for source, target in FILES.items():
        (OUT / target).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / source, OUT / target)
    add_demo_logins(ROOT / "out" / "demo" / "roadsos.db", OUT / "demo_logins.json")
    (OUT / "public").mkdir()
    (OUT / "public" / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    files = [p for p in OUT.rglob("*") if p.is_file() and ".vercel" not in p.parts]
    print(f"{len(files)} files, {sum(p.stat().st_size for p in files) / 1e6:.1f} MB in {OUT}")


if __name__ == "__main__":
    main()
