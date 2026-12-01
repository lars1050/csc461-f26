"""validate.py -- check submission files before they are merged.

    python tools/validate.py data/jsmith_S2.csv  # check one file
    python tools/validate.py                            # check every file in data/

Errors (the file can't be used) make the script exit with code 1, which also
fails the GitLab pipeline for that push. Warnings are things to fix
when you can, such as too few windows of one class.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from schema import (CLASSES, COLUMNS, L_COLS, LABELS, R_COLS, DATA_DIR,
                    TARGET_PER_CLASS, load_rotation, load_stations, parse_filename,
                    read_submission)


def validate_file(path, stations, rotation=None):
    """Return (errors, warnings, dataframe or None) for one submission file (one student, one station)."""
    path = Path(path)
    errors, warnings = [], []

    file_user, file_station = parse_filename(path)
    if file_user is None:
        errors.append(f"file name should be <username>_<station>.csv, with your Augsburg username "
                      f"in lowercase, like jsmith_S2.csv (got {path.name})")
    elif not any(file_station.lower() == s.lower() for s in stations):
        errors.append(f"file name {path.name}: unknown station {file_station}; known: {', '.join(stations)}")
    try:
        rows, problems, notes = read_submission(path)
    except OSError as e:
        return [f"could not read file: {e}"], warnings, None
    warnings.extend(notes)

    for lineno, msg in problems[:5]:
        errors.append(f"line {lineno}: {msg}")
    if len(problems) > 5:
        errors.append(f"... and {len(problems) - 5} more bad lines")
    if not rows:
        errors.append("no data rows found (rows start with your username)")
        return errors, warnings, None

    df = pd.DataFrame(rows)
    lines = df.pop("_line")

    users = sorted(set(df.user))
    if file_user is not None and users != [file_user]:
        errors.append(f"username in the rows {users} doesn't match the file name {path.name}")
    in_rows = sorted(set(df.station))
    if file_station is not None and [s.lower() for s in in_rows] != [file_station.lower()]:
        errors.append(f"station in the rows {in_rows} doesn't match the file name {path.name} "
                      "(each station goes in its own file)")

    bad_station = sorted(set(df.station) - set(stations))
    if bad_station:
        errors.append(f"unknown station(s) {bad_station}; known: {', '.join(stations)}")
    bad_label = sorted(set(df.label) - set(LABELS))
    if bad_label:
        errors.append(f"unknown label(s): {bad_label}")

    samples = df[["baseL", "baseR"] + L_COLS + R_COLS].to_numpy()
    if ((samples < 0) | (samples > 1023)).any():
        errors.append("sample values must be between 0 and 1023")

    dup = df.duplicated(subset=COLUMNS, keep="first")
    if dup.any():
        first = ", ".join(str(n) for n in lines[dup].head(5))
        errors.append(f"{dup.sum()} rows appear twice (block pasted twice?), e.g. line(s) {first}")

    if errors:
        return errors, warnings, df

    # ---- warnings: usable, but worth fixing -------------------------------
    counts = df.label.value_counts()
    for c in CLASSES:
        if counts.get(c, 0) < TARGET_PER_CLASS:
            warnings.append(f"{c}: {counts.get(c, 0)} windows (target {TARGET_PER_CLASS} per station)")

    used = set(df.station)
    if rotation and file_user in rotation:
        assigned = rotation[file_user]
        extra = sorted(used - assigned)
        if extra:
            warnings.append(f"recorded at {extra}, but your assigned stations are {sorted(assigned)}")

    # trial numbers count 1..10 within each block; a jump means rows were missed when copying
    trials = df.trial.to_numpy()
    for i in range(1, len(trials)):
        if trials[i] != 1 and trials[i] != trials[i - 1] + 1:
            warnings.append(f"line {lines.iloc[i]}: trial {trials[i]} follows trial {trials[i - 1]} "
                            "(some rows may be missing from a copy)")
            break

    L = df[L_COLS].to_numpy()
    R = df[R_COLS].to_numpy()
    swipe = df.label.isin(["left", "right"]).to_numpy()
    cut = swipe & ((L.argmin(axis=1) >= 47) | (R.argmin(axis=1) >= 47))
    if swipe.sum() and cut.sum() / swipe.sum() > 0.10:
        warnings.append(f"{cut.sum()} of {swipe.sum()} swipes are cut off at the end of the window (too slow?)")
    # direction check: a right swipe crosses the L sensor first, a left swipe the R sensor first
    iL, iR = L.argmin(axis=1), R.argmin(axis=1)
    looks = np.where(np.abs(iL - iR) <= 1, "unclear", np.where(iL < iR, "right", "left"))
    for station in sorted(used):
        for label, opposite in (("left", "right"), ("right", "left")):
            block = (df.station == station).to_numpy() & (df.label == label).to_numpy()
            n_opp, n_same = int((looks[block] == opposite).sum()), int((looks[block] == label).sum())
            if n_opp >= 3 and n_opp > n_same:
                warnings.append(f"{station} {label}: {n_opp} of {block.sum()} windows look like "
                                f"{opposite} swipes ({'L' if opposite == 'right' else 'R'} sensor went dark first). "
                                f"Swiping the wrong way, or labels mixed up?")
    dip = np.maximum(df.baseL.to_numpy() - L.min(axis=1), df.baseR.to_numpy() - R.min(axis=1))
    weak = int((dip < 15).sum())
    if weak:
        warnings.append(f"{weak} windows barely dip (under 15 counts); check the rig and hand height")

    return errors, warnings, df


def main(paths):
    stations = load_stations()
    rotation = load_rotation()
    if not paths:
        paths = sorted(DATA_DIR.glob("*.csv"))
    if not paths:
        print("No submission files found.")
        return 0
    n_bad = 0
    for path in paths:
        errors, warnings, df = validate_file(path, stations, rotation)
        status = "FAIL" if errors else "OK  "
        size = f"{len(df)} windows" if df is not None else ""
        print(f"{status} {Path(path).name}  {size}")
        for e in errors:
            print(f"     error:   {e}")
        for w in warnings:
            print(f"     warning: {w}")
        if df is not None and not errors:
            table = df.pivot_table(index="station", columns="label", values="trial",
                                   aggfunc="count", fill_value=0)
            print("     " + table.to_string().replace("\n", "\n     "))
        n_bad += bool(errors)
    print(f"\n{len(paths) - n_bad} of {len(paths)} files passed.")
    return 1 if n_bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
