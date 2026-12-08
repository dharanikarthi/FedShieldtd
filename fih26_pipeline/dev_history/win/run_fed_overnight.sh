#!/bin/bash
# Overnight (after all submissions): FedShield LOCAL / FEDERATED / FEDERATED+PSI on the SAME window features, for the jury comparison.
PY=/d/FedShield/.venv/Scripts/python.exe; LOG=/d/datasets/analysis/win/logs; S=D:/datasets/work/win/full/shared/v1
export FIH_ROOT=C:/fih_v3 FIH_OUT=$S FIH_CONFIG="D:/datasets/project/fedshield_config.yaml" FEDSHIELD_SRC="D:/FedShield" OMP_NUM_THREADS=6 NUMBA_NUM_THREADS=6
stamp() { echo "== $(date '+%H:%M:%S') $*" | tee -a "$LOG/progress.txt"; }
until grep -qE "T2 \+ D3 READY|T2 .*FAILED" /d/datasets/work/t2/logs/progress.txt 2>/dev/null; do sleep 120; done
cd /d/datasets/analysis
for k in F L FP; do
  stamp "FedShield $k (jury comparison)"; t=$(date +%s)
  $PY -I nb23/nb23_local_fed.py "$S" --part=$k > "$LOG/fed_$k.log" 2>&1; echo "== $(date +%H:%M) fed $k rc=$? $(( ($(date +%s)-t)/60 )) min" >> "$LOG/progress.txt"
done
$PY -I /d/datasets/work/ens/compare_fed.py > "$LOG/fed_compare.log" 2>&1; stamp "FED COMPARISON READY: D:/datasets/work/FINAL/fed_vs_pooled.json"
