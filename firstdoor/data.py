"""Loading and saving the files in data/."""
import csv
import io
import json
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

CAPABILITIES = ("emergency", "ct", "neuro", "ortho", "surgeon")
PERIODS = ("day", "night")
VALUES = ("yes", "no", "unknown")

HOSPITAL_COLUMNS = (
    ["id", "name", "lat", "lon", "phone", "landmark"]
    + [f"{c}_{p}" for c in CAPABILITIES for p in PERIODS]
    + ["blood", "pmrahat_designated", "source", "checked_by", "checked_on"]
)
STAND_COLUMNS = ["id", "name", "lat", "lon", "landmark"]
CAMERA_COLUMNS = STAND_COLUMNS + ["video"]
AMBULANCE_COLUMNS = ["id", "name", "lat", "lon", "kind"]
SURVEY_COLUMNS = [
    "response_id", "stand_id", "date", "time", "phase", "had_card_before", "scenario_id",
    "category", "named_hospital_id", "other_name", "seconds", "notes",
]
DRIVE_COLUMNS = [
    "route_id", "from_id", "to_id", "date", "start_time", "actual_minutes", "weather",
    "setting", "vehicle",
]
SYNTHETIC = "SYNTHETIC"


class DataError(Exception):
    """A problem in a data file that a person has to fix."""


@dataclass
class Hospital:
    id: str
    name: str = ""
    lat: "float | None" = None
    lon: "float | None" = None
    phone: str = ""
    landmark: str = ""
    caps: dict = field(default_factory=dict)
    blood: str = "unknown"
    pmrahat_designated: str = "unknown"
    source: str = ""
    checked_by: str = ""
    checked_on: "date | None" = None

    def capability(self, name, period):
        return self.caps.get(f"{name}_{period}", "unknown")


@dataclass
class Stand:
    id: str
    name: str
    lat: float
    lon: float
    landmark: str = ""


@dataclass
class Site:
    """A place an alert can come from: a camera, or a landmark such as a stand."""
    id: str
    name: str
    lat: float
    lon: float
    landmark: str = ""
    video: str = ""  # cameras only: a local video file, never committed


@dataclass
class Ambulance:
    """A base in the SIMULATED fleet."""
    id: str
    name: str
    lat: float
    lon: float
    kind: str = "BLS"  # ALS carries life support, BLS does not


@dataclass
class Config:
    city: str = ""
    center_lat: "float | None" = None
    center_lon: "float | None" = None
    radius_km: float = 10
    as_of: date = field(default_factory=date.today)
    T_minutes: float = 15
    nearest_tolerance_minutes: float = 5
    fracture_tolerance_minutes: float = 10
    stale_days: int = 30
    grid_spacing_m: float = 500
    language: str = "en"
    doctor_reviewed: bool = False


def parse_date(text, where):
    text = (text or "").strip()
    if not text:
        return None
    # Day first: that is how Excel writes dates on an Indian locale.
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    raise DataError(f"{where}: cannot read the date '{text}'. Use YYYY-MM-DD.")


def period_of(text):
    """'day' from 08:00 up to 20:00, otherwise 'night' (assumption, see README)."""
    text = (text or "").strip().upper()
    for fmt in ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M%p", "%I:%M:%S %p"):
        try:
            hour = datetime.strptime(text, fmt).hour
            return "day" if 8 <= hour < 20 else "night"
        except ValueError:
            pass
    raise DataError(f"cannot read the time '{text}'. Use HH:MM, 24-hour.")


def read_text(path):
    raw = Path(path).read_bytes()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252")  # Excel's plain "CSV" on Windows


def read_rows(path, required):
    """Rows as dicts of stripped strings. A missing file is an empty list."""
    path = Path(path)
    if not path.exists():
        return []
    reader = csv.DictReader(io.StringIO(read_text(path), newline=""))
    missing = [c for c in required if c not in (reader.fieldnames or [])]
    if missing:
        raise DataError(f"{path.name}: missing column(s) {', '.join(missing)}")
    rows = []
    for row in reader:
        clean = {k: (v or "").strip() for k, v in row.items() if k}
        if any(clean.values()):
            rows.append(clean)
    return rows


def write_rows(path, columns, rows):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
    except PermissionError:
        raise DataError(f"cannot write {path}. Close it in Excel and run again.")


def _number(text, where):
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        raise DataError(f"{where}: '{text}' is not a number")


def _value(row, column, where):
    value = row.get(column, "").lower() or "unknown"
    if value not in VALUES:
        raise DataError(f"{where}, column {column}: '{value}' must be yes, no or unknown")
    return value


def _check_ids(items, filename):
    seen = set()
    for item in items:
        if not item.id:
            raise DataError(f"{filename}: a row has no id")
        if item.id in seen:
            raise DataError(f"{filename}: id {item.id} appears twice")
        seen.add(item.id)
    return items


def load_hospitals(path):
    hospitals = []
    for row in read_rows(path, ["id", "name", "lat", "lon", "checked_on"]):
        where = f"hospitals.csv row {row['id']}"
        hospitals.append(Hospital(
            id=row["id"],
            name=row["name"],
            lat=_number(row["lat"], where),
            lon=_number(row["lon"], where),
            phone=row.get("phone", ""),
            landmark=row.get("landmark", ""),
            caps={f"{c}_{p}": _value(row, f"{c}_{p}", where)
                  for c in CAPABILITIES for p in PERIODS},
            blood=_value(row, "blood", where),
            pmrahat_designated=_value(row, "pmrahat_designated", where),
            source=row.get("source", ""),
            checked_by=row.get("checked_by", ""),
            checked_on=parse_date(row["checked_on"], f"{where}, column checked_on"),
        ))
    return _check_ids(hospitals, "hospitals.csv")


def hospital_row(h):
    row = {
        "id": h.id, "name": h.name, "lat": "" if h.lat is None else h.lat,
        "lon": "" if h.lon is None else h.lon, "phone": h.phone, "landmark": h.landmark,
        "blood": h.blood, "pmrahat_designated": h.pmrahat_designated, "source": h.source,
        "checked_by": h.checked_by,
        "checked_on": h.checked_on.isoformat() if h.checked_on else "",
    }
    row.update(h.caps)
    return row


def _placed(path):
    """(row, id, name, lat, lon) for a file of places. A missing file has none."""
    for row in read_rows(path, STAND_COLUMNS[:4]):
        where = f"{Path(path).name} row {row['id']}"
        lat, lon = _number(row["lat"], where), _number(row["lon"], where)
        if lat is None or lon is None:
            raise DataError(f"{where}: needs lat and lon")
        yield row, row["id"], row["name"] or row["id"], lat, lon


def load_stands(path):
    stands = [Stand(pid, name, lat, lon, row.get("landmark", ""))
              for row, pid, name, lat, lon in _placed(path)]
    return _check_ids(stands, "stands.csv")


def load_cameras(path):
    cameras = [Site(pid, name, lat, lon, row.get("landmark", ""), row.get("video", ""))
               for row, pid, name, lat, lon in _placed(path)]
    return _check_ids(cameras, "cameras.csv")


def load_ambulances(path):
    units = [Ambulance(pid, name, lat, lon, row.get("kind") or "BLS")
             for row, pid, name, lat, lon in _placed(path)]
    return _check_ids(units, "ambulances.csv")


def load_survey(folder):
    """survey.csv plus any phone exports beside it (survey_*.csv), each answer once."""
    folder = Path(folder)
    rows, seen = [], set()
    for path in [folder / "survey.csv", *sorted(folder.glob("survey_*.csv"))]:
        for row in read_rows(path, ["stand_id", "time", "phase", "category",
                                    "named_hospital_id"]):
            rid = row.get("response_id")
            if rid not in seen:
                rows.append(row)
            if rid:
                seen.add(rid)
    return rows


def load_drive_times(path):
    return read_rows(path, ["from_id", "to_id", "start_time", "actual_minutes"])


def load_config(data_dir, root, as_of=None):
    """config.json in the data folder, else in the project folder, else the example."""
    candidates = [Path(data_dir) / "config.json", Path(root) / "config.json",
                  Path(root) / "config.example.json"]
    values = {}
    for path in candidates:
        if path.exists():
            try:
                values = json.loads(read_text(path))
            except json.JSONDecodeError as err:
                raise DataError(f"{path}: not valid JSON ({err})")
            break
    cfg = Config(**{k: v for k, v in values.items() if k in Config.__dataclass_fields__})
    for name in ("center_lat", "center_lon", "radius_km", "T_minutes",
                 "nearest_tolerance_minutes", "fracture_tolerance_minutes", "stale_days",
                 "grid_spacing_m"):
        value = getattr(cfg, name)
        if isinstance(value, str):
            setattr(cfg, name, _number(value, f"config {name}"))
    chosen = as_of or values.get("as_of")
    cfg.as_of = parse_date(chosen, "config as_of") or date.today()
    return cfg


@dataclass
class Dataset:
    folder: Path
    hospitals: list
    stands: list
    survey: list
    drives: list
    cameras: list = field(default_factory=list)
    ambulances: list = field(default_factory=list)

    @property
    def sites(self):
        """Every place an alert can name."""
        landmarks = [Site(s.id, s.name, s.lat, s.lon, s.landmark) for s in self.stands]
        return [*self.cameras, *landmarks]

    @property
    def routable(self):
        return [h for h in self.hospitals if h.lat is not None and h.lon is not None]

    @property
    def synthetic(self):
        texts = [h.name + h.source for h in self.hospitals]
        texts += [s.name for s in [*self.stands, *self.cameras, *self.ambulances]]
        texts += [r.get("response_id", "") + r.get("notes", "") for r in self.survey]
        texts += [r.get("route_id", "") for r in self.drives]
        return any(SYNTHETIC in t for t in texts)


def load_dataset(folder):
    folder = Path(folder)
    if not folder.is_dir():
        raise DataError(f"data folder not found: {folder}")
    return Dataset(
        folder=folder,
        hospitals=load_hospitals(folder / "hospitals.csv"),
        stands=load_stands(folder / "stands.csv"),
        survey=load_survey(folder),
        drives=load_drive_times(folder / "drive_times.csv"),
        cameras=load_cameras(folder / "cameras.csv"),
        ambulances=load_ambulances(folder / "ambulances.csv"),
    )
