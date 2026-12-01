"""evaluate.py -- compare the hand-written rule, a decision tree and a tiny neural network.

    python train/evaluate.py                              # uses combined/swipes_all.csv
    python train/evaluate.py combined/fake_swipes.csv     # try it on fake data first
    python train/evaluate.py --depth 3 --hidden 4         # try other model sizes

Honest testing: every model is scored only on data it never trained on.
  * Leave one student out: train on everyone else, test on that student.
    Does the model work for a new person?
  * Leave one station out: train on the other stations, test on that one.
    Does the model work in lighting it has never seen?
The results are printed as accuracy per held-out group and a confusion matrix.
"""
import argparse
import warnings

import numpy as np
from sklearn.exceptions import ConvergenceWarning
from sklearn.metrics import confusion_matrix
from sklearn.neural_network import MLPClassifier
from sklearn.tree import DecisionTreeClassifier, export_text

from features import (CLASSES, FEATURE_NAMES, N_FEATURES, load_dataset,
                      make_features, rule_predict)


def make_models(depth, hidden):
    return {
        "decision tree": lambda: DecisionTreeClassifier(max_depth=depth, min_samples_leaf=5,
                                                        random_state=0),
        "neural network": lambda: MLPClassifier(hidden_layer_sizes=(hidden,), activation="relu",
                                                alpha=1e-3, max_iter=3000, random_state=0),
    }


def show_confusion(y_true, y_pred):
    cm = confusion_matrix(y_true, y_pred, labels=CLASSES)
    print("        predicted ->  " + "  ".join(f"{c:>6}" for c in CLASSES))
    for c, row in zip(CLASSES, cm):
        print(f"        actual {c:>6}  " + "  ".join(f"{n:>6}" for n in row))


def held_out_test(df, X, y, group_col, models):
    groups = df[group_col].to_numpy()
    names = sorted(set(groups))
    what = "student" if group_col == "user" else group_col
    if len(names) < 2:
        print(f"\n(Only one {what} in the data, so leave-one-{what}-out is skipped.)")
        return {}
    print(f"\n=== Leave one {what} out ({len(names)} {what}s) ===")
    rule = rule_predict(df)
    preds = {"rule": rule.copy(), **{m: np.empty(len(y), dtype=object) for m in models}}
    for g in names:
        test = groups == g
        for m, make in models.items():
            preds[m][test] = make().fit(X[~test], y[~test]).predict(X[test])

    header = f"  {what:>10}  " + "  ".join(f"{m:>14}" for m in preds)
    print(header)
    for g in names:
        test = groups == g
        print(f"  {g:>10}  " + "  ".join(f"{(p[test] == y[test]).mean():>14.0%}" for p in preds.values()))
    print(f"  {'overall':>10}  " + "  ".join(f"{(p == y).mean():>14.0%}" for p in preds.values()))
    return preds


def main():
    ap = argparse.ArgumentParser(description="Compare the rule, a decision tree and a neural network.")
    ap.add_argument("data", nargs="?", default=None, help="combined CSV (default combined/swipes_all.csv)")
    ap.add_argument("--depth", type=int, default=5, help="decision tree max depth (default 5)")
    ap.add_argument("--hidden", type=int, default=8, help="neural network hidden neurons (default 8)")
    a = ap.parse_args()
    warnings.filterwarnings("ignore", category=ConvergenceWarning)

    df = load_dataset(a.data)
    X, y = make_features(df), df.label.to_numpy()
    print(f"{len(df)} windows from {df.user.nunique()} students at {df.station.nunique()} stations")
    print("Windows per class: " + ", ".join(f"{c} {int((y == c).sum())}" for c in CLASSES))
    n_params = N_FEATURES * a.hidden + a.hidden + a.hidden * len(CLASSES) + len(CLASSES)
    print(f"Inputs per window: {N_FEATURES}.  Tree depth <= {a.depth}.  "
          f"Network {N_FEATURES} -> {a.hidden} -> {len(CLASSES)} = {n_params} weights "
          f"({n_params * 4} bytes as floats).")

    models = make_models(a.depth, a.hidden)
    by_student = held_out_test(df, X, y, "user", models)
    by_station = held_out_test(df, X, y, "station", models)

    for title, preds in (("leave one student out", by_student), ("leave one station out", by_station)):
        for m, p in preds.items():
            print(f"\nConfusion matrix, {m}, {title}:")
            show_confusion(y, p)

    tree = models["decision tree"]().fit(X, y)
    print(f"\nDecision tree trained on all the data ({tree.get_n_leaves()} leaves). "
          "Each question compares one input (sensor @ time) with a threshold;")
    print("inputs are 'shade': 0 = normal light, 0.2 = 20% darker.\n")
    print(export_text(tree, feature_names=FEATURE_NAMES, decimals=3))


if __name__ == "__main__":
    main()
