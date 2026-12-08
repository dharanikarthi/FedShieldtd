#!/bin/bash
# Full-data models after G1: pooled (NB1) and local/federated (NB2/NB3) as parallel processes, 4 at a time.
PY=/d/FedShield/.venv/Scripts/python.exe
S=D:/datasets/work/full/shared/v1
LOG=/d/datasets/analysis/full_models_logs; mkdir -p $LOG
cd /d/datasets/analysis
run() {   # name, command...
  n=$1; shift; t=$(date +%s); "$@" > $LOG/$n.log 2>&1; rc=$?
  echo "$(date +%H:%M) $n finished rc=$rc in $(( ($(date +%s)-t)/60 )) min"
}
export FIH_CUSTOMERS="D:/datasets/archive (8)/customers/customers.parquet"
export -f run; export PY S LOG
printf '%s\n' \
  "F|$PY -I nb23/nb23_local_fed.py $S --part=F" \
  "FP|$PY -I nb23/nb23_local_fed.py $S --part=FP" \
  "F_with_liens|$PY -I nb23/nb23_local_fed.py $S --part=F_with_liens" \
  "NB1|bash -c '$PY -I nb1/nb1_r1.py $S && $PY -I nb1/nb1_r2_lr.py $S'" \
  "L|$PY -I nb23/nb23_local_fed.py $S --part=L" \
  "L_with_liens|$PY -I nb23/nb23_local_fed.py $S --part=L_with_liens" \
  "PSI|$PY -I nb23/nb23_local_fed.py $S --part=PSI" \
| xargs -P 3 -I{} bash -c 'line="{}"; run "${line%%|*}" bash -c "${line#*|}"'
echo "$(date +%H:%M) merging"
$PY -I nb23/nb23_local_fed.py $S --merge > $LOG/merge.log 2>&1; echo "merge rc=$?"
echo "ALL MODELS DONE"
