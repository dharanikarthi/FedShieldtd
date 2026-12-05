#!/bin/bash
# D1 Task 2 + D3 Task 1 on full v3 data. Starts after the Task 1 submission is written (no competition with it).
set -uo pipefail
PY=/d/FedShield/.venv/Scripts/python.exe; W=/d/datasets/work/t2; LOG=$W/logs; mkdir -p "$LOG" /d/datasets/analysis/tmp
stamp() { echo "== $(date '+%H:%M:%S') $*" | tee -a "$LOG/progress.txt"; }
stamp "waiting for the Task 1 submission"
until grep -qE "SUBMISSION READY|FAILED" /d/datasets/analysis/win/logs/progress.txt; do sleep 60; done
export T2_MEM=4GB T2_THREADS=4 T2_TMP=C:/fih_tmp
stamp "Task 2 features (full v3)"
$PY $W/t2_features.py C:/fih_v3 D:/datasets/work/t2/full >> "$LOG/features.log" 2>&1 || { stamp "T2 FEATURES FAILED"; exit 1; }
tail -7 "$LOG/features.log" >> "$LOG/progress.txt"
stamp "Task 2 train / validate / score + D3 sessions"
$PY $W/t2_train.py D:/datasets/work/t2/full D:/datasets/work/t2/full_out "C:/fih_v3/archive (7)" > "$LOG/train.log" 2>&1 || { stamp "T2 TRAIN FAILED"; exit 1; }
grep -v Warning "$LOG/train.log" | tail -30 >> "$LOG/progress.txt"
stamp "T2 + D3 READY: D:/datasets/work/t2/full_out/"
