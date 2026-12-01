#!/bin/bash
# train_all.sh -- combine the submissions, evaluate the models, and export them for the Arduino.
#
#   ./train_all.sh                          # default sizes: tree depth 5, 8 hidden neurons
#   ./train_all.sh --depth 3 --hidden 4     # smaller models (same sizes used for evaluate and export)
#
# Steps:
#   1. tools/combine.py    data/*.csv -> combined/swipes_all.csv (skips files that fail validation)
#   2. train/evaluate.py   tests the tree and network on held-out students and stations
#   3. train/export.py     trains on all the data, writes swipe_classifier/model_tree.h and model_ann.h
#
# The evaluate output is also saved to combined/evaluate_report.txt.

set -euo pipefail
cd "$(dirname "$0")"          # run from the project folder, wherever the script is called from

PYTHON=${PYTHON:-python3}

echo "=== 1. Combining submissions ==="
"$PYTHON" tools/combine.py

echo
echo "=== 2. Evaluating models $* ==="
"$PYTHON" train/evaluate.py "$@" | tee combined/evaluate_report.txt

echo
echo "=== 3. Exporting models $* ==="
"$PYTHON" train/export.py "$@"

echo
echo "Done. Open swipe_classifier/swipe_classifier.ino, set USE_ANN (0 = tree, 1 = network), and upload."
