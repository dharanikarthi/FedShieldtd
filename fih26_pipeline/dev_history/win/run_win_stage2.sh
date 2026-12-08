#!/bin/bash
# Window run, stage 2 (after the feature build): S5 features -> contract -> models -> T5+T6 scoring -> final checks.
# Waits for the running feature build (nb0_features.py) to finish; re-runs it (resumes from checkpoints) if it died.
set -uo pipefail
PY=/d/FedShield/.venv/Scripts/python.exe
B=/d/datasets/work/vm_win/build/analysis
export FIH_ROOT=C:/fih_v3 FIH_OUT=D:/datasets/work/win/full/shared/v1 FIH_MEM=4GB FIH_THREADS=6
export FIH_CUSTOMERS="C:/fih_v3/archive (8)/customers/customers.parquet"
export FIH_CONFIG="D:/datasets/project/fedshield_config.yaml" FEDSHIELD_SRC="D:/FedShield"
S=$FIH_OUT; RES=D:/datasets/work/win/full; LOG=/d/datasets/analysis/win/logs
stamp() { echo "== $(date '+%H:%M:%S') $*" | tee -a "$LOG/progress.txt"; }
feat_running() { powershell -NoProfile -Command "(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { \$_.CommandLine -match 'nb0_features' }).Count" | tr -d '\r'; }

stamp "stage 2 waiting for features"
for try in 1 2 3; do
  while [ ! -f "$S/_features_log.json" ] && [ "$(feat_running)" != "0" ]; do sleep 60; done
  [ -f "$S/_features_log.json" ] && break
  stamp "features process ended without output: re-running (resume from checkpoints), try $try"
  (cd "$B/nb0" && $PY -I nb0_features.py --full >> "$LOG/features.log" 2>&1)
done
[ -f "$S/_features_log.json" ] || { stamp "FEATURES FAILED"; exit 1; }
stamp "features done: $(cat "$S/_features_log.json" | tr -d '\n' | cut -c1-160)"

if [ ! -f "$S/s5_features.parquet" ]; then
  stamp "S5 features (time-gated)"; $PY /d/datasets/work/vm_win/s5_features.py "$S" "D:/datasets/update_check/s5/s5_data" > "$LOG/s5.log" 2>&1 || { stamp "S5 FAILED (continuing without S5)"; }
fi
if [ ! -f "$S/manifest.json" ]; then
  cp /d/datasets/work/dev/shared/v1/{feature_dict.csv,leakage_log.csv,data_card.md} "$S/"
  stamp "contract"; (cd "$B/nb0" && $PY -I nb0_contract.py --full) > "$LOG/contract.log" 2>&1 || { stamp "CONTRACT FAILED"; exit 1; }
  grep -E '"checks"' -A14 "$LOG/contract.log" >> "$LOG/progress.txt"
fi

cd /d/datasets/analysis
export OMP_NUM_THREADS=6 NUMBA_NUM_THREADS=6
job() { n=$1; shift; [ -f "$LOG/$n.done" ] && return 0; t=$(date +%s); "$@" > "$LOG/$n.log" 2>&1; rc=$?
        [ $rc -eq 0 ] && touch "$LOG/$n.done"; echo "$(date +%H:%M) $n rc=$rc $(( ($(date +%s)-t)/60 )) min" | tee -a "$LOG/progress.txt"; }
export -f job; export PY S LOG
score_all() {
  $PY /d/datasets/work/vm_win/score_win.py "$S" "$RES" C:/fih_v3 > "$LOG/score.log" 2>&1 || { stamp "SCORING FAILED"; return 1; }
  tail -1 "$LOG/score.log" >> "$LOG/progress.txt"
  $PY /d/datasets/work/vm_v3/final_checks.py "$RES" "C:/fih_v3/archive (8)/sample_submission_mule_accounts.csv" > "$LOG/final_checks.log" 2>&1
  tail -20 "$LOG/final_checks.log" >> "$LOG/progress.txt"
  # pick F or F_S5 by holdout average precision, then write the five D2 per-bank files from it
  BEST=$($PY -c "import json; b=json.load(open('$RES/final_checks.json'))['backtest']['models']; c={k:v['avg_precision'] for k,v in b.items() if k in ('F','F_S5')}; print(max(c, key=c.get))")
  cp "$RES/submission_$BEST.csv" "$RES/FINAL_D1_submission.csv"
  $PY /d/datasets/work/vm_v3/d2_submissions.py "$RES/FINAL_D1_submission.csv" "$RES/FINAL_D2" >> "$LOG/progress.txt" 2>&1
  stamp "SUBMISSION READY: FINAL_D1_submission.csv = $BEST; D2 files in FINAL_D2/"
}
# 1) the two submission candidates first
stamp "models: F (no S5) and F_with_liens (= F with S5), in parallel"
printf '%s\n' F F_with_liens | xargs -P 2 -I{} bash -c 'job {} "$PY" -I nb23/nb23_local_fed.py "$S" --part={}'
[ -f "$LOG/F.done" ] || { stamp "F FAILED"; exit 1; }
stamp "scoring T5 + T6, final checks, D2 files"; score_all
# 2) extras for the FedShield story (pooled / privacy / local); then re-score so their files exist too
stamp "extras: NB1 pooled, FP, L (2 at a time)"
printf '%s\n' NB1 FP L | xargs -P 2 -I{} bash -c '
  n={}
  if [ "$n" = NB1 ]; then job NB1 bash /d/datasets/analysis/v3b/nb1_chain.sh "$S"
  else job "$n" "$PY" -I nb23/nb23_local_fed.py "$S" --part="$n"; fi'
stamp "re-scoring with extras"; score_all
stamp "ALL DONE"
