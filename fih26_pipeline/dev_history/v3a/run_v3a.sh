#!/bin/bash
# Option A models: v1 features + v3 labels. Same scripts/config as the full run; lien variants skipped.
PY=/d/FedShield/.venv/Scripts/python.exe
S=D:/datasets/work/v3a/shared/v1
LOG=/d/datasets/analysis/v3a/logs; mkdir -p $LOG
cd /d/datasets/analysis
run() { n=$1; shift; t=$(date +%s); "$@" > $LOG/$n.log 2>&1; echo "$(date +%H:%M) $n rc=$? $(( ($(date +%s)-t)/60 )) min"; }
export FIH_CUSTOMERS="D:/datasets/archive (8)/customers/customers.parquet"
export -f run; export PY S LOG
printf '%s\n' \
  "F|$PY -I nb23/nb23_local_fed.py $S --part=F" \
  "FP|$PY -I nb23/nb23_local_fed.py $S --part=FP" \
  "NB1|bash -c '$PY -I nb1/nb1_r1.py $S && $PY -I nb1/nb1_r2_lr.py $S'" \
  "L|$PY -I nb23/nb23_local_fed.py $S --part=L" \
  "L_with_liens|$PY -I nb23/nb23_local_fed.py $S --part=L_with_liens" \
  "F_with_liens|$PY -I nb23/nb23_local_fed.py $S --part=F_with_liens" \
  "PSI|$PY -I nb23/nb23_local_fed.py $S --part=PSI" \
| xargs -P 3 -I{} bash -c 'line="{}"; run "${line%%|*}" bash -c "${line#*|}"'
echo "$(date +%H:%M) merging"
$PY -I nb23/nb23_local_fed.py $S --merge > $LOG/merge.log 2>&1; echo "merge rc=$?"
echo "ALL DONE"
