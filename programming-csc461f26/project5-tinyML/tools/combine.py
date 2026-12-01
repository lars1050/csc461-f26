"""combine.py -- merge every valid submission into one class dataset (instructor).

    python tools/combine.py                         # writes combined/swipes_all.csv
    python tools/combine.py --out data/class.csv

Files that fail validation are left out and listed. Use --strict to stop instead.
The combined file has a header row and a lighting column taken from stations/.
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

from schema import ROOT, STATIONS_PER_STUDENT, DATA_DIR, load_rotation, load_stations
from validate import validate_file


def main():
    ap = argparse.ArgumentParser(description="Combine submissions into one CSV.")
    ap.add_argument("--out", default=str(ROOT / "combined" / "swipes_all.csv"))
    ap.add_argument("--strict", action="store_true", help="stop if any file fails")
    a = ap.parse_args()

    stations = load_stations()
    rotation = load_rotation()
    paths = sorted(DATA_DIR.glob("*.csv"))
    if not paths:
        sys.exit("No files in data/.")

    frames, skipped = [], []
    for path in paths:
        errors, _, df = validate_file(path, stations, rotation)
        if errors:
            skipped.append((path.name, errors))
        else:
            frames.append(df)

    if skipped:
        print("Left out (failed validation):")
        for name, errors in skipped:
            print(f"  {name}: {'; '.join(errors)}")
        if a.strict:
            sys.exit(1)
    if not frames:
        sys.exit("No valid files to combine.")

    all_df = pd.concat(frames, ignore_index=True)
    all_df.insert(2, "lighting", all_df.station.map(lambda s: stations[s]["lighting"]))
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    all_df.to_csv(out, index=False)

    print(f"\nWrote {len(all_df)} windows from {all_df.user.nunique()} students "
          f"({len(frames)} files) to {out}\n")
    print("Windows per station and label:")
    print(all_df.pivot_table(index="station", columns="label", values="trial",
                             aggfunc="count", fill_value=0, margins=True, margins_name="total"))
    print("\nStudents per station:")
    print(all_df.groupby("station").user.nunique().to_string())

    per_student = all_df.groupby("user").station.nunique()
    few = per_student[per_student < STATIONS_PER_STUDENT]
    if len(few):
        print(f"\nStudents with fewer than {STATIONS_PER_STUDENT} valid station files:")
        for user, n in few.items():
            print(f"  {user}: {', '.join(sorted(set(all_df.station[all_df.user == user])))}")


if __name__ == "__main__":
    main()
