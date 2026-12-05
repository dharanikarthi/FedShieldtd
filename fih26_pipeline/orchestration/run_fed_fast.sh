#!/bin/bash
# Faster FedShield: parts run in parallel (F already running) -> compare -> fed bagging on 12 threads.
PY=/d/FedShield/.venv/Scripts/python.exe; P=/d/datasets/work/overnight_progress.txt; LG=/d/datasets/analysis/win/logs
W=D:/datasets/work/win/full; SH=$W/shared/v1; LOGD=/d/datasets/work/overnight_logs
stamp() { echo "== $(date '+%H:%M:%S') $*" >> "$P"; }
export FIH_ROOT=C:/fih_v3 FIH_OUT=$SH FIH_CONFIG="D:/datasets/project/fedshield_config.yaml" FEDSHIELD_SRC="D:/FedShield" OMP_NUM_THREADS=6 NUMBA_NUM_THREADS=6
cd /d/datasets/analysis
part() { local k=$1 t=$(date +%s); $PY -I nb23/nb23_local_fed.py "$SH" --part=$k > "$LG/fed_$k.log" 2>&1; echo "== $(date '+%H:%M:%S') FedShield $k rc=$? $(( ($(date +%s)-t)/60 )) min" >> "$P"; }
stamp "FAST MODE: FP started in parallel with F; L starts when F ends"
part FP & FPJ=$!
until grep -qE "part done|Traceback|Error" "$LG/fed_F.log" 2>/dev/null; do sleep 20; done
stamp "FedShield F finished: $(grep -E 'part done|Error' $LG/fed_F.log | tail -1 | cut -c1-120)"
part L & LJ=$!
wait $FPJ $LJ
$PY -I /d/datasets/work/ens/compare_fed.py > $LG/fed_compare.log 2>&1 && stamp "FED COMPARISON READY: FINAL/fed_vs_pooled.json" || stamp "FED COMPARISON FAILED"
stamp "fed experiment start (12 threads)"
FED_THREADS=12 FED_MEM=9GB $PY -I /d/datasets/work/fed_exp/fed_exp.py "$SH" "$W" D:/datasets/work/fed_exp/out > $LOGD/fed.log 2>&1 \
  && stamp "FED EXP DONE: $(grep 'FED EXP DONE' $LOGD/fed.log | cut -c1-200)" || stamp "FED EXP FAILED (see overnight_logs/fed.log)"
$PY -I /d/datasets/work/FINAL_metrics.py > /d/datasets/work/FINAL/final_metrics.log 2>&1; stamp "final metrics refreshed"
stamp "CHAIN DONE"
