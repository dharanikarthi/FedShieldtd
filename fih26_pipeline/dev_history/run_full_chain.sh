#!/bin/bash
# Full chain: features (resumable) -> contract -> all models in parallel. Splits/folds already exist in work/full/shared/v1.
PY=/d/FedShield/.venv/Scripts/python.exe
export FIH_MEM=8GB
OUT=/d/datasets/work/full/shared/v1
cd /d/datasets/analysis/nb0
for try in 1 2 3; do   # resumes from checkpoints if a step dies
  echo "STEP features (try $try)"; $PY -I nb0_features.py --full && break
done || { echo "FEATURES FAILED"; exit 1; }
cp /d/datasets/work/dev/shared/v1/{feature_dict.csv,leakage_log.csv,data_card.md} $OUT/
echo "STEP contract"; $PY -I nb0_contract.py --full || { echo "CONTRACT FAILED"; exit 1; }
echo "STEP models"; bash /d/datasets/analysis/run_full_models.sh
echo "CHAIN DONE"
