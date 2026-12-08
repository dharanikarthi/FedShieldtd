#!/bin/bash
# Window run on the laptop. Waits for Option B (ALL DONE / FAILED) and the v3 download (DOWNLOAD OK), then:
# splits -> folds -> features -> contract -> F, FP, L, NB1 (2 at a time) -> score T5+T6 -> final checks.
set -uo pipefail
PY=/d/FedShield/.venv/Scripts/python.exe
B=/d/datasets/work/vm_win/build/analysis            # patched + tested nb0 scripts
export FIH_ROOT=C:/fih_v3 FIH_OUT=D:/datasets/work/win/full/shared/v1 FIH_MEM=4GB FIH_THREADS=6
export FIH_CUSTOMERS="C:/fih_v3/archive (8)/customers/customers.parquet"
export FIH_CONFIG="D:/datasets/project/fedshield_config.yaml" FEDSHIELD_SRC="D:/FedShield"
S=$FIH_OUT; RES=D:/datasets/work/win/full; LOG=/d/datasets/analysis/win/logs
mkdir -p "$S" "$LOG" /c/fih_v3/analysis/tmp
stamp() { echo "== $(date '+%H:%M:%S') $*" | tee -a "$LOG/progress.txt"; }

stamp "starting features now (4 GB cap) alongside Option B"
until grep -q "DOWNLOAD OK" /c/fih_v3/download.log 2>/dev/null; do
  grep -qE "Traceback|MISSING" /c/fih_v3/download.log 2>/dev/null && { stamp "DOWNLOAD PROBLEM (C:/fih_v3/download.log)"; exit 1; }
  sleep 60; done

cd "$B/nb0"
if [ ! -f "$S/splits.parquet" ]; then
  stamp "splits"
  $PY -I nb0_splits.py --full > "$LOG/splits.log" 2>&1 || { stamp "SPLITS FAILED"; exit 1; }
  OUT="$S" $PY -I - > "$LOG/folds.log" 2>&1 <<'P' || { stamp "FOLDS FAILED"; exit 1; }
import os, pandas as pd
OUT = os.environ["OUT"]
e = pd.read_parquet(f'{OUT}/_ent_candidates.parquet')
e['fold'] = e['fold_ring_id'].astype(int); e['group_id'] = e['ring_id']
e['is_val'] = (e.role == 'train') & (e.fold == 4); e['is_holdout'] = e.role == 'holdout'; e['is_test'] = e.role == 'test'
tc = set(e[e.role == 'train'].customer_id); e['new_cust_after_T2'] = e.is_holdout & ~e.customer_id.isin(tc)
e[['account_id','customer_id','group_id','bank_id','snap','T','fold','is_val','is_holdout','is_test','new_cust_after_T2']].to_parquet(f'{OUT}/splits.parquet', index=False)
e[['account_id','snap','y','flag_date']].to_parquet(f'{OUT}/_labels_raw.parquet', index=False)
print('folds ok', len(e)); print(e[e.role != 'test'].groupby(['snap', 'bank_id']).y.agg(['size', 'sum']).to_string())
P
  tail -30 "$LOG/folds.log" >> "$LOG/progress.txt"
fi
if [ ! -f "$S/features_raw.parquet" ]; then
  for try in 1 2 3; do stamp "features (try $try)"; $PY -I nb0_features.py --full >> "$LOG/features.log" 2>&1 && break; done
  [ -f "$S/features_raw.parquet" ] || { stamp "FEATURES FAILED"; exit 1; }
fi
if [ ! -f "$S/manifest.json" ]; then
  cp /d/datasets/work/dev/shared/v1/{feature_dict.csv,leakage_log.csv,data_card.md} "$S/"
  stamp "contract"; $PY -I nb0_contract.py --full > "$LOG/contract.log" 2>&1 || { stamp "CONTRACT FAILED"; exit 1; }
fi

stamp "waiting for Option B to finish before training"
until grep -qE "ALL DONE|FAILED" /d/datasets/analysis/v3b/logs/progress.txt; do sleep 60; done
cd /d/datasets/analysis
export OMP_NUM_THREADS=6 NUMBA_NUM_THREADS=6
job() { n=$1; shift; [ -f "$LOG/$n.done" ] && return 0; t=$(date +%s); "$@" > "$LOG/$n.log" 2>&1; rc=$?
        [ $rc -eq 0 ] && touch "$LOG/$n.done"; echo "$(date +%H:%M) $n rc=$rc $(( ($(date +%s)-t)/60 )) min" | tee -a "$LOG/progress.txt"; }
export -f job; export PY S LOG
stamp "models (2 at a time)"
printf '%s\n' F NB1 FP L | xargs -P 2 -I{} bash -c '
  n={}
  if [ "$n" = NB1 ]; then job NB1 bash /d/datasets/analysis/v3b/nb1_chain.sh "$S"
  else job "$n" "$PY" -I nb23/nb23_local_fed.py "$S" --part="$n"; fi'
[ -f "$LOG/F.done" ] || { stamp "F FAILED"; exit 1; }
stamp "scoring T5 + T6"
$PY /d/datasets/work/vm_win/score_win.py "$S" "$RES" C:/fih_v3 > "$LOG/score.log" 2>&1 || { stamp "SCORING FAILED"; exit 1; }
tail -1 "$LOG/score.log" >> "$LOG/progress.txt"
stamp "final checks"
$PY /d/datasets/work/vm_v3/final_checks.py "$RES" "C:/fih_v3/archive (8)/sample_submission_mule_accounts.csv" > "$LOG/final_checks.log" 2>&1
tail -15 "$LOG/final_checks.log" >> "$LOG/progress.txt"
stamp "ALL DONE"
