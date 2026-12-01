"""schema.py -- the one definition of the dataset format, shared by every tool.

Submission files are pasted from the Arduino Serial Monitor, so they have no
header and may contain '#' status lines. read_submission() handles all of that.
Change things here (not in the individual scripts) if the format ever changes.
"""
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIONS_DIR = ROOT / "stations"
DATA_DIR = ROOT / "data"
ROTATION_FILE = STATIONS_DIR / "rotation.csv"

N = 50                                     # samples per sensor per window
LABELS = ["left", "right", "hover", "other"]
CLASSES = ["left", "right", "hover"]       # the classes with a per-person target
TARGET_PER_CLASS = 10                      # windows per class in each station file
STATIONS_PER_STUDENT = 2                   # station files each student should submit
USER_RE = re.compile(r"^[a-z0-9][a-z0-9.-]{0,19}$")    # Augsburg username, lowercase
TIMESTAMP_RE = re.compile(r"^\d{1,2}:\d{2}:\d{2}(\.\d+)?\s*->\s*")  # Serial Monitor timestamps

META = ["user", "station", "label", "trial", "baseL", "baseR"]
L_COLS = [f"L{i}" for i in range(N)]
R_COLS = [f"R{i}" for i in range(N)]
COLUMNS = META + L_COLS + R_COLS           # one row as the board prints it
INT_COLS = ["trial", "baseL", "baseR"] + L_COLS + R_COLS


def parse_filename(path):
    """Split a submission file name like jsmith_S2.csv into ("jsmith", "S2").

    Returns (None, None) if the name doesn't have that form.
    """
    path = Path(path)
    if path.suffix != ".csv" or "_" not in path.stem:
        return None, None
    user, station = path.stem.rsplit("_", 1)
    if not USER_RE.match(user) or not station:
        return None, None
    return user, station


def load_stations():
    """Return {station_id: config dict} for every station file in stations/."""
    stations = {}
    for path in sorted(STATIONS_DIR.glob("*.json")):
        cfg = json.loads(path.read_text())
        stations[cfg["station"]] = cfg
    return stations


def load_rotation():
    """Return {username: {station, ...}} from stations/rotation.csv, if it has entries."""
    rotation = {}
    if not ROTATION_FILE.exists():
        return rotation
    for raw in ROTATION_FILE.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.lower().startswith("username"):
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 2:
            rotation[parts[0].lower()] = {p for p in parts[1:] if p}
    return rotation


def read_submission(path):
    """Read a pasted submission file.

    Returns (rows, problems, notes):
      rows      list of dicts, one per data line, with (file line number) under "_line"
      problems  list of (line number, message) for lines that can't be used
      notes     list of messages about things that were fixed automatically
    """
    rows, problems, notes = [], [], []
    text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    if text.lstrip().startswith("{\\rtf"):
        return rows, [(1, "file was saved as rich text; save it as plain text (.csv)")], notes
    n_stamped = 0
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if TIMESTAMP_RE.match(line):                 # timestamps were on: strip them
            line = TIMESTAMP_RE.sub("", line, count=1).strip()
            n_stamped += 1
        if not line or line.startswith("#") or line.startswith("user,"):
            continue
        values = next(csv.reader([line]))
        if len(values) != len(COLUMNS):
            problems.append((lineno, f"{len(values)} values, expected {len(COLUMNS)} "
                                     "(row cut off or two rows joined while copying?)"))
            continue
        row = dict(zip(COLUMNS, (v.strip() for v in values)))
        try:
            for c in INT_COLS:
                row[c] = int(row[c])
        except ValueError:
            problems.append((lineno, "contains a value that isn't a whole number"))
            continue
        row["_line"] = lineno
        rows.append(row)
    if n_stamped:
        notes.append(f"{n_stamped} lines had Serial Monitor timestamps; they were ignored, "
                     "but please turn timestamps off")
    return rows, problems, notes
