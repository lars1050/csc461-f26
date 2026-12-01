"""check_data.py -- plot random windows of each class to eyeball data quality.

    python tools/check_data.py data/jsmith_S2.csv
    python tools/check_data.py combined/swipes_all.csv --station S5
"""
import argparse

import matplotlib.pyplot as plt
import pandas as pd

from schema import CLASSES, L_COLS, R_COLS, read_submission


def load(path):
    with open(path, encoding="utf-8-sig") as f:
        first = f.readline()
    if first.startswith("user,station,lighting"):   # the combined file has a header
        return pd.read_csv(path)
    rows, problems, _ = read_submission(path)
    for lineno, msg in problems:
        print(f"{path} line {lineno}: {msg} (skipped)")
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--station", default=None, help="only plot one station")
    ap.add_argument("--per-class", type=int, default=5)
    a = ap.parse_args()

    df = pd.concat([load(f) for f in a.files], ignore_index=True)
    if a.station and len(df):
        df = df[df.station == a.station]
    labels = [c for c in CLASSES if len(df) and (df.label == c).any()]
    if not labels:
        raise SystemExit("No left/right/hover windows to plot.")

    fig, axes = plt.subplots(len(labels), a.per_class, figsize=(2.8 * a.per_class, 2.4 * len(labels)),
                             sharey=True, squeeze=False)
    for row, label in zip(axes, labels):
        rows = df[df.label == label]
        sample = rows.sample(min(a.per_class, len(rows)), random_state=0)
        for ax, (_, w) in zip(row, sample.iterrows()):
            ax.plot(w[L_COLS].to_numpy(dtype=float), label="L (A0)")
            ax.plot(w[R_COLS].to_numpy(dtype=float), label="R (A1)")
            ax.set_title(f"{label}: {w.user} {w.station} #{w.trial}", fontsize=9)
        for ax in row[len(sample):]:
            ax.axis("off")
    axes[0][0].legend(fontsize=8)
    fig.supxlabel("sample (20 ms each)")
    fig.supylabel("reading (0-1023)")
    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    main()
