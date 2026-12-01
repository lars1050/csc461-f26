"""validate.py -- check your data file before you push it to the class GitLab repo.

    python validate.py jsmith_S2.csv              # check one station file
    python validate.py jsmith_S1.csv jsmith_S2.csv  # check both

Runs the same checks the instructor's combine step uses. Needs only Python 3 (no extra
packages).

  ERROR    the file will be left out of the class dataset. Fix it before you push.
  warning  the file will be accepted, but something is worth a look.
"""
import csv
import re
import sys
from pathlib import Path

# ---- the dataset format (must match tools/schema.py in the GitLab repo) -----
N = 50                                     # samples per sensor per window
STATIONS = ["S1", "S2", "S3", "S4", "S5"]
LABELS = ["left", "right", "hover", "other"]
CLASSES = ["left", "right", "hover"]
TARGET_PER_CLASS = 10                      # windows per class in each station file
USER_RE = re.compile(r"^[a-z0-9][a-z0-9.-]{0,19}$")
TIMESTAMP_RE = re.compile(r"^\d{1,2}:\d{2}:\d{2}(\.\d+)?\s*->\s*")

META = ["user", "station", "label", "trial", "baseL", "baseR"]
L_COLS = [f"L{i}" for i in range(N)]
R_COLS = [f"R{i}" for i in range(N)]
COLUMNS = META + L_COLS + R_COLS
INT_COLS = ["trial", "baseL", "baseR"] + L_COLS + R_COLS


def read_submission(path):
    """Return (rows, problems, notes) for a file pasted from the Serial Monitor."""
    rows, problems, notes = [], [], []
    text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    if text.lstrip().startswith("{\\rtf"):
        return rows, [(1, "file was saved as rich text; save it as plain text (.csv)")], notes
    n_stamped = 0
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if TIMESTAMP_RE.match(line):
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


def parse_filename(path):
    """Split a file name like jsmith_S2.csv into ("jsmith", "S2"), or (None, None)."""
    path = Path(path)
    if path.suffix != ".csv" or "_" not in path.stem:
        return None, None
    user, station = path.stem.rsplit("_", 1)
    if not USER_RE.match(user) or not station:
        return None, None
    return user, station


def looks_like(row):
    """Which swipe a window looks like from which sensor went dark first: 'left', 'right' or 'unclear'."""
    iL = min(range(N), key=lambda i: row[L_COLS[i]])
    iR = min(range(N), key=lambda i: row[R_COLS[i]])
    if abs(iL - iR) <= 1:
        return "unclear"
    return "right" if iL < iR else "left"     # L dark first = hand moving right


def validate_file(path):
    """Return (errors, warnings, rows)."""
    path = Path(path)
    errors, warnings = [], []

    file_user, file_station = parse_filename(path)
    if file_user is None:
        errors.append(f"file name should be <username>_<station>.csv, with your Augsburg username "
                      f"in lowercase, like jsmith_S2.csv (got {path.name})")
    elif not any(file_station.lower() == s.lower() for s in STATIONS):
        errors.append(f"file name {path.name}: unknown station {file_station}; known: {', '.join(STATIONS)}")
    try:
        rows, problems, notes = read_submission(path)
    except OSError as e:
        return [f"could not read file: {e}"], warnings, []
    warnings.extend(notes)

    for lineno, msg in problems[:5]:
        errors.append(f"line {lineno}: {msg}")
    if len(problems) > 5:
        errors.append(f"... and {len(problems) - 5} more bad lines")
    if not rows:
        errors.append("no data rows found (rows start with your username)")
        return errors, warnings, rows

    users = sorted({r["user"] for r in rows})
    if file_user is not None and users != [file_user]:
        errors.append(f"username in the rows {users} doesn't match the file name {path.name}")
    in_rows = sorted({r["station"] for r in rows})
    if file_station is not None and [s.lower() for s in in_rows] != [file_station.lower()]:
        errors.append(f"station in the rows {in_rows} doesn't match the file name {path.name} "
                      "(each station goes in its own file)")

    bad_station = sorted({r["station"] for r in rows} - set(STATIONS))
    if bad_station:
        errors.append(f"unknown station(s) {bad_station}; known: {', '.join(STATIONS)}")
    bad_label = sorted({r["label"] for r in rows} - set(LABELS))
    if bad_label:
        errors.append(f"unknown label(s): {bad_label}")

    sample_cols = ["baseL", "baseR"] + L_COLS + R_COLS
    if any(not 0 <= r[c] <= 1023 for r in rows for c in sample_cols):
        errors.append("sample values must be between 0 and 1023")

    seen, dup_lines = set(), []
    for r in rows:
        key = tuple(r[c] for c in COLUMNS)
        if key in seen:
            dup_lines.append(r["_line"])
        seen.add(key)
    if dup_lines:
        first = ", ".join(str(n) for n in dup_lines[:5])
        errors.append(f"{len(dup_lines)} rows appear twice (block pasted twice?), e.g. line(s) {first}")

    if errors:
        return errors, warnings, rows

    # ---- warnings: usable, but worth fixing ----------------------------------
    counts = {c: sum(r["label"] == c for r in rows) for c in CLASSES}
    for c in CLASSES:
        if counts[c] < TARGET_PER_CLASS:
            warnings.append(f"{c}: {counts[c]} windows (target {TARGET_PER_CLASS} per station)")

    used = {r["station"] for r in rows}

    for prev, cur in zip(rows, rows[1:]):
        if cur["trial"] != 1 and cur["trial"] != prev["trial"] + 1:
            warnings.append(f"line {cur['_line']}: trial {cur['trial']} follows trial {prev['trial']} "
                            "(some rows may be missing from a copy)")
            break

    def argmin(vals):
        return min(range(len(vals)), key=vals.__getitem__)

    swipes = [r for r in rows if r["label"] in ("left", "right")]
    cut = sum(argmin([r[c] for c in L_COLS]) >= 47 or argmin([r[c] for c in R_COLS]) >= 47
              for r in swipes)
    if swipes and cut / len(swipes) > 0.10:
        warnings.append(f"{cut} of {len(swipes)} swipes are cut off at the end of the window (too slow?)")
    # direction check: a right swipe crosses the L sensor first, a left swipe the R sensor first
    for station in sorted(used):
        for label, opposite in (("left", "right"), ("right", "left")):
            block = [r for r in swipes if r["station"] == station and r["label"] == label]
            seen = [looks_like(r) for r in block]
            if seen.count(opposite) >= 3 and seen.count(opposite) > seen.count(label):
                warnings.append(f"{station} {label}: {seen.count(opposite)} of {len(block)} windows look like "
                                f"{opposite} swipes ({'L' if opposite == 'right' else 'R'} sensor went dark first). "
                                f"Swiping the wrong way, or labels mixed up?")
    weak = sum(max(r["baseL"] - min(r[c] for c in L_COLS),
                   r["baseR"] - min(r[c] for c in R_COLS)) < 15 for r in rows)
    if weak:
        warnings.append(f"{weak} windows barely dip (under 15 counts); check the rig and hand height")

    return errors, warnings, rows


def summary_table(rows):
    """Windows per station and label, as text."""
    stations = sorted({r["station"] for r in rows})
    labels = [l for l in LABELS if any(r["label"] == l for r in rows)]
    lines = ["station " + "".join(f"{l:>7}" for l in labels)]
    for s in stations:
        n = [sum(r["station"] == s and r["label"] == l for r in rows) for l in labels]
        lines.append(f"{s:<8}" + "".join(f"{x:>7}" for x in n))
    return lines


def main(paths):
    if not paths:
        print("Usage: python validate.py <username>_<station>.csv")
        return 2
    n_bad = 0
    for path in paths:
        errors, warnings, rows = validate_file(path)
        print(f"{'FAIL' if errors else 'OK  '} {Path(path).name}  {len(rows)} windows")
        for e in errors:
            print(f"     ERROR:   {e}")
        for w in warnings:
            print(f"     warning: {w}")
        if rows and not errors:
            for line in summary_table(rows):
                print("     " + line)
        n_bad += bool(errors)
    if n_bad:
        print("\nFix the ERRORs above before pushing; as it is, the file would be left out of the class dataset.")
    else:
        print("\nReady to push.")
    return 1 if n_bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
