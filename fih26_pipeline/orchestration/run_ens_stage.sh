#!/bin/bash
# Replaces run_win_stage2.sh (FedShield models dropped): features -> contract -> pooled ensemble -> D1 + D2 files -> SUBMISSION READY
set -uo pipefail
PY=/d/FedShield/.venv/Scripts/python.exe
B=/d/datasets/work/vm_win/build/analysis
export FIH_ROOT=C:/fih_v3 FIH_OUT=D:/datasets/work/win/full/shared/v1 FIH_MEM=6GB FIH_THREADS=4
export FIH_CUSTOMERS="C:/fih_v3/archive (8)/customers/customers.parquet"
export FIH_CONFIG="D:/datasets/project/fedshield_config.yaml" FEDSHIELD_SRC="D:/FedShield"
S=$FIH_OUT; RES=D:/datasets/work/win/full; LOG=/d/datasets/analysis/win/logs
stamp() { echo "== $(date '+%H:%M:%S') $*" | tee -a "$LOG/progress.txt"; }
feat_running() { powershell -NoProfile -Command "(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { \$_.CommandLine -match 'nb0_features' }).Count" | tr -d '\r'; }
stamp "ensemble stage waiting for features"
for try in 1 2 3; do
  while [ ! -f "$S/_features_log.json" ] && [ "$(feat_running)" != "0" ]; do sleep 60; done
  [ -f "$S/_features_log.json" ] && break
  stamp "features process ended without output: re-running (resume from checkpoints), try $try"
  (cd "$B/nb0" && $PY -I nb0_features.py --full >> "$LOG/features.log" 2>&1)
done
[ -f "$S/_features_log.json" ] || { stamp "FEATURES FAILED"; exit 1; }
stamp "features done"
if [ ! -f "$S/s5_features.parquet" ]; then
  $PY /d/datasets/work/vm_win/s5_features.py "$S" "D:/datasets/update_check/s5/s5_data" > "$LOG/s5.log" 2>&1 || stamp "S5 features step error (continuing without S5)"
fi
if [ ! -f "$S/manifest.json" ]; then
  cp /d/datasets/work/dev/shared/v1/{feature_dict.csv,leakage_log.csv,data_card.md} "$S/"
  stamp "contract"; (cd "$B/nb0" && $PY -I nb0_contract.py --full) > "$LOG/contract.log" 2>&1 || { stamp "CONTRACT FAILED"; exit 1; }
  grep -E '"checks"' -A14 "$LOG/contract.log" >> "$LOG/progress.txt"
fi
stamp "pooled ensemble (LightGBM + CatBoost + XGBoost, negative bagging)"
ENS_THREADS=6 ENS_MEM=4GB $PY -I /d/datasets/work/ens/ens_train.py "$S" "$RES" "C:/fih_v3/archive (8)" > "$LOG/ens.log" 2>&1 || { stamp "ENSEMBLE FAILED"; exit 1; }
grep -E "HOLDOUT|blend|feature set|ENS DONE" "$LOG/ens.log" >> "$LOG/progress.txt"
cp "$RES/submission_ENS.csv" "$RES/FINAL_D1_submission.csv"
$PY /d/datasets/work/vm_v3/d2_submissions.py "$RES/FINAL_D1_submission.csv" "$RES/FINAL_D2" >> "$LOG/progress.txt" 2>&1
stamp "SUBMISSION READY: FINAL_D1_submission.csv = ENS; D2 files in FINAL_D2/"
