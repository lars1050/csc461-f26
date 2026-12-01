"""make_fake_data.py -- generate a FAKE class dataset to try the Part 2 pipeline.

    python train/make_fake_data.py                   # writes combined/fake_swipes.csv
    python train/evaluate.py combined/fake_swipes.csv

The fake windows imitate real ones: a hand's shadow passing over two photocells
(or settling over both, for a hover), slow photocell response, sensor noise, and
different light levels per station. Students vary in speed, hand size and height.
Use it to check that everything runs before the real data is in. Never mix it
with real data, and don't read anything into its accuracy numbers.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from schema import CLASSES, L_COLS, N, R_COLS, ROOT, load_stations  # noqa: E402

DT = 0.020                   # 20 ms per reading
PRE = 10                     # readings kept from before the trigger
SPACING = 5.0                # cm between the two photocells
STATION_LIGHT = {"S1": 900, "S2": 650, "S3": 450, "S4": 750, "S5": 170}


def is_dark(v, base):
    return (base - v) > max(base * 0.10, 15)


def photocell(signal, tau=0.03):
    """Photocells respond slowly: first-order lag with time constant tau (s)."""
    a = 1 - np.exp(-DT / tau)
    out = np.empty_like(signal)
    out[0] = signal[0]
    for i in range(1, len(signal)):
        out[i] = out[i - 1] + a * (signal[i] - out[i - 1])
    return out


def coverage(x_hand, x_sensor, width, soft=1.2):
    """How much of a sensor the shadow covers (0..1) when the hand is at x_hand (cm)."""
    d = np.abs(x_hand - x_sensor) - width / 2
    return 0.5 * (1 - np.tanh(d / soft * 2))       # 1 inside the shadow, 0 outside, soft edge


def one_window(rng, label, user, base_l, base_r):
    """Simulate 3 s of readings, apply the board's trigger, return (L, R) windows."""
    t = np.arange(150) * DT
    width = user["width"] * rng.uniform(0.9, 1.1)
    depth = np.clip(user["depth"] * rng.uniform(0.7, 1.3), 0.12, 0.7)
    xs = (-SPACING / 2, SPACING / 2)
    if label == "hover":
        t0, ramp = rng.uniform(0.6, 0.9), rng.uniform(0.12, 0.3)
        offset = rng.normal(0, 0.6) + user["hover_bias"]       # hand not perfectly centred
        tilt = rng.normal(0, 0.02)                              # one side may arrive a bit first
        cov_l = np.clip((t - t0 - tilt) / ramp, 0, 1) * coverage(offset, xs[0], width + 2)
        cov_r = np.clip((t - t0 + tilt) / ramp, 0, 1) * coverage(offset, xs[1], width + 2)
    else:
        speed = np.clip(user["speed"] * rng.lognormal(0, 0.35), 15, 160)   # cm/s
        direction = 1 if label == "right" else -1
        x = direction * (-25 + speed * (t - 0.6))
        cov_l = coverage(x, xs[0], width)
        cov_r = coverage(x, xs[1], width)
    sig_l = base_l * (1 - depth * np.clip(cov_l, 0, 1))
    sig_r = base_r * (1 - depth * np.clip(cov_r, 0, 1))
    L = photocell(sig_l) + rng.normal(0, 1.5, len(t))
    R = photocell(sig_r) + rng.normal(0, 1.5, len(t))
    L = np.clip(np.round(L), 0, 1023).astype(int)
    R = np.clip(np.round(R), 0, 1023).astype(int)
    for i in range(PRE, len(t) - N + PRE):                    # the board's trigger
        if is_dark(L[i], base_l) or is_dark(R[i], base_r):
            s = i - (PRE - 1)
            return L[s:s + N], R[s:s + N]
    return None                                               # too faint to trigger


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--students", type=int, default=15)
    ap.add_argument("--per-class", type=int, default=40, help="windows per class per student")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default=str(ROOT / "combined" / "fake_swipes.csv"))
    a = ap.parse_args()

    rng = np.random.default_rng(a.seed)
    stations = load_stations()
    names = [s for s in STATION_LIGHT if s in stations]
    rows = []
    for k in range(a.students):
        user = {"name": f"fake{k + 1:02d}",
                "speed": rng.uniform(35, 90), "width": rng.uniform(3.5, 8.0),
                "depth": rng.uniform(0.18, 0.45), "hover_bias": rng.normal(0, 0.8)}
        pair = [names[k % len(names)], names[(k + 2) % len(names)]]
        for st in pair:
            light = STATION_LIGHT[st] * rng.uniform(0.9, 1.1)
            base_l, base_r = light * rng.uniform(0.92, 1.08), light * rng.uniform(0.92, 1.08)
            for label in CLASSES:
                kept = 0
                while kept < a.per_class // len(pair):
                    w = one_window(rng, label, user, base_l, base_r)
                    if w is None:
                        continue
                    kept += 1
                    bl = int(base_l + rng.normal(0, 1))
                    br = int(base_r + rng.normal(0, 1))
                    rows.append([user["name"], st, stations[st]["lighting"], label,
                                 (kept - 1) % 10 + 1, bl, br] + list(w[0]) + list(w[1]))

    cols = ["user", "station", "lighting", "label", "trial", "baseL", "baseR"] + L_COLS + R_COLS
    df = pd.DataFrame(rows, columns=cols)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    print(f"Wrote {len(df)} FAKE windows from {a.students} fake students to {out}")
    print(df.pivot_table(index="station", columns="label", values="trial", aggfunc="count", fill_value=0))


if __name__ == "__main__":
    main()
