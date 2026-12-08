#!/bin/bash
# Full-data dress rehearsal of the Kaggle NB0 pipeline on this PC (same scripts, --full).
set -e
PY=/d/FedShield/.venv/Scripts/python.exe
cd /d/datasets/analysis/nb0
export FIH_MEM=6GB
OUT=/d/datasets/work/full/shared/v1; mkdir -p $OUT
echo "STEP splits"; $PY -I nb0_splits.py --full
echo "STEP folds"; $PY -I - <<'EOF'
import pandas as pd
OUT = 'D:/datasets/work/full/shared/v1'
e = pd.read_parquet(f'{OUT}/_ent_candidates.parquet')
e['fold'] = e['fold_ring_id'].astype(int); e['group_id'] = e['ring_id']
e['is_val'] = (e.role == 'train') & (e.fold == 4); e['is_holdout'] = e.role == 'holdout'; e['is_test'] = e.role == 'test'
tc = set(e[e.role == 'train'].customer_id); e['new_cust_after_T2'] = e.is_holdout & ~e.customer_id.isin(tc)
e[['account_id','customer_id','group_id','bank_id','snap','T','fold','is_val','is_holdout','is_test','new_cust_after_T2']].to_parquet(f'{OUT}/splits.parquet', index=False)
e[['account_id','snap','y','flag_date']].to_parquet(f'{OUT}/_labels_raw.parquet', index=False)
print('folds ok', len(e))
EOF
echo "STEP features"; $PY -I nb0_features.py --full
cp /d/datasets/work/dev/shared/v1/{feature_dict.csv,leakage_log.csv,data_card.md} $OUT/
echo "STEP contract"; $PY -I nb0_contract.py --full
echo "ALL DONE"
