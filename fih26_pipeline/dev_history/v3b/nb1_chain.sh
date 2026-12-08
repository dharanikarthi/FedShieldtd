#!/bin/bash
# pooled models: R1 first (writes metrics_nb1.json), then R2 + LR (reads it)
set -e
PY=/d/FedShield/.venv/Scripts/python.exe
cd /d/datasets/analysis
"$PY" -I nb1/nb1_r1.py "$1"
"$PY" -I nb1/nb1_r2_lr.py "$1"
