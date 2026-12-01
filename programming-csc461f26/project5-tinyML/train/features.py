"""features.py -- turn a recorded window into model inputs (Part 2).

The SAME steps run on the Metro in swipe_classifier/swipe_classifier.ino
(function makeFeatures). If you change anything here, change it there too,
or the board will see different numbers than the model was trained on.

For each sensor:
  1. shade = 1 - reading / baseline   (0 in normal light, about 0.15 for a light
     shadow, larger for a deep one). Dividing by the baseline makes bright and
     dim stations look alike.
  2. average neighbouring pairs: 50 readings -> 25 values, one per 40 ms.
Inputs = 25 L values then 25 R values = 50 numbers per window.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from schema import CLASSES, L_COLS, N, R_COLS, ROOT  # noqa: E402

PAIR = 2                         # readings averaged together
N_STEPS = N // PAIR              # 25 time steps per sensor
N_FEATURES = 2 * N_STEPS         # 50 inputs
STEP_MS = 20 * PAIR              # 40 ms per time step
FEATURE_NAMES = ([f"L@{i * STEP_MS}ms" for i in range(N_STEPS)]
                 + [f"R@{i * STEP_MS}ms" for i in range(N_STEPS)])
DEFAULT_DATA = ROOT / "combined" / "swipes_all.csv"


def shade(readings, baseline):
    """readings: (windows, 50) array; baseline: (windows,) array -> (windows, 25)."""
    base = np.maximum(baseline.astype(float), 1.0)[:, None]
    s = 1.0 - readings.astype(float) / base
    return s.reshape(len(s), N_STEPS, PAIR).mean(axis=2)


def make_features(df):
    """DataFrame of windows -> (windows, 50) feature array."""
    L = shade(df[L_COLS].to_numpy(), df["baseL"].to_numpy())
    R = shade(df[R_COLS].to_numpy(), df["baseR"].to_numpy())
    return np.hstack([L, R]).astype(np.float32)


def rule_predict(df):
    """Hand-written baseline: which sensor got darkest first?"""
    iL = df[L_COLS].to_numpy().argmin(axis=1)
    iR = df[R_COLS].to_numpy().argmin(axis=1)
    out = np.where(iL < iR, "right", "left")          # L dark first = hand moving right
    return np.where(np.abs(iL - iR) <= 1, "hover", out)


def load_dataset(path=None):
    """Load the combined class CSV and keep the left/right/hover windows."""
    path = Path(path or DEFAULT_DATA)
    if not path.exists():
        sys.exit(f"{path} not found. Run tools/combine.py first "
                 "(or train/make_fake_data.py to try things out).")
    df = pd.read_csv(path)
    df = df[df.label.isin(CLASSES)].reset_index(drop=True)
    if df.empty:
        sys.exit(f"No left/right/hover windows in {path}.")
    return df
