#!/bin/bash
# Option B on the laptop: v3 features built on the platform (features_raw, splits, labels, entities)
# -> contract -> 7 model jobs (3 at a time) -> merge -> T4 scores + Kaggle submissions.
# Layout: FIH_ROOT=D:/datasets/work/v3b ; contract in $FIH_ROOT/work/full/shared/v1 ; small v3 Kaggle files in "$FIH_ROOT/archive (8)".
set -uo pipefail
PY=/d/FedShield/.venv/Scripts/python.exe
export FIH_ROOT=D:/datasets/work/v3b
R=/d/datasets/work/v3b; OUT=$R/work/full/shared/v1; S=D:/datasets/work/v3b/work/full/shared/v1
LOG=/d/datasets/analysis/v3b/logs; mkdir -p "$OUT" "$LOG" "$R/archive (8)/labels_train"
export FIH_CUSTOMERS="D:/datasets/update_check/fih26-d1-core-banking/customers/customers.parquet"
export FIH_CONFIG="D:/datasets/project/fedshield_config.yaml" FEDSHIELD_SRC="D:/FedShield"
stamp() { echo "== $(date '+%H:%M:%S') $*" | tee -a "$LOG/progress.txt"; }

# inputs from the platform (dropped in D:/datasets root) -> contract folder
for f in features_raw.parquet splits.parquet _labels_raw.parquet _ent_candidates.parquet; do
  [ -f "$OUT/$f" ] || mv "/d/datasets/$f" "$OUT/$f" || { stamp "MISSING $f"; exit 1; }
done
cp /d/datasets/work/dev/shared/v1/{feature_dict.csv,leakage_log.csv,data_card.md} "$OUT/"
U=/d/datasets/update_check/fih26-d1-core-banking
cp "$U/sample_submission_mule_accounts.csv" "$R/archive (8)/"; cp "$U"/labels_train/mule_flags_*.parquet "$R/archive (8)/labels_train/"

# sanity: v3 inputs really are v3 (T4 = 2025-09-30)
$PY -c "
import pandas as pd; s=pd.read_parquet('$S/splits.parquet')
print(s.groupby('snap')['T'].first().astype(str).to_dict()); assert str(s[s.snap=='T4']['T'].iloc[0])[:10]=='2025-09-30', 'not v3 splits'
print('rows', len(s))" | tee -a "$LOG/progress.txt" || { stamp "INPUT CHECK FAILED"; exit 1; }

if [ ! -f "$OUT/manifest.json" ]; then
  stamp "contract"
  (cd /d/datasets/analysis/nb0 && $PY -I nb0_contract.py --full) > "$LOG/contract.log" 2>&1 || { stamp "CONTRACT FAILED"; exit 1; }
fi

stamp "models (3 at a time)"
cd /d/datasets/analysis
job() { n=$1; shift; [ -f "$LOG/$n.done" ] && return 0; t=$(date +%s); "$@" > "$LOG/$n.log" 2>&1; rc=$?
        [ $rc -eq 0 ] && touch "$LOG/$n.done"; echo "$(date +%H:%M) $n rc=$rc $(( ($(date +%s)-t)/60 )) min" | tee -a "$LOG/progress.txt"; }
export -f job; export PY S LOG
printf '%s\n' NB1 F FP L F_with_liens L_with_liens PSI | xargs -P 3 -I{} bash -c '
  n={}
  if [ "$n" = NB1 ]; then job NB1 bash /d/datasets/analysis/v3b/nb1_chain.sh "$S"
  else job "$n" "$PY" -I nb23/nb23_local_fed.py "$S" --part="$n"; fi'
for n in NB1 F FP L F_with_liens L_with_liens PSI; do [ -f "$LOG/$n.done" ] || { stamp "JOB $n FAILED"; exit 1; }; done
stamp "merge"
$PY -I nb23/nb23_local_fed.py "$S" --merge > "$LOG/merge.log" 2>&1 || { stamp "MERGE FAILED"; exit 1; }
stamp "T4 scores + submissions"
$PY /d/datasets/work/vm_v3/score_t4.py "$S" "D:/datasets/work/v3b/work/full" "D:/datasets/work/v3b" > "$LOG/score_t4.log" 2>&1 || { stamp "SCORING FAILED"; exit 1; }
tail -2 "$LOG/score_t4.log"
stamp "ALL DONE"
