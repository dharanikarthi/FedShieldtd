"""Score D1 Task 2 / D3 Task 1 with the SAVED picked payment models (3-seed bag), bank by bank, checkpointing each bank.
Used after the 01:30 reboot killed t2_train.py during scoring (training had finished and the models were saved).

    python t2_score_saved.py FEAT_DIR OUT_DIR D3_DIR
"""
import glob
import json
import os
import sys
import time

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd

FEAT, OUT, D3 = sys.argv[1], sys.argv[2], sys.argv[3]
TH = int(os.environ.get("T2_THREADS", "10"))
t0 = time.time()
CATS = ["ch", "ses_auth", "gender", "occupation", "income_band", "rural_urban", "kyc_risk_rating"]
DROP = {"txn_id", "bank_id", "account_id", "month", "txn_ts", "y", "part", "w"}
files = sorted(glob.glob(f"{FEAT}/t2_*.parquet"))
# category levels exactly as in training (train + valid rows)
tv = pd.concat([pd.read_parquet(f, columns=CATS, filters=[("part", "in", ["train", "valid"])]) for f in files], ignore_index=True)
cats = {c: sorted(tv[c].dropna().astype(str).unique()) for c in CATS}
del tv
models = [lgb.Booster(model_file=f"{OUT}/t2_lgb_bag{i}.txt") for i in (1, 2, 3)]   # picked: bag3 (valid AP 0.6576)
X = models[0].feature_name()


def prep(d):
    for c in CATS:
        d[c] = pd.Categorical(d[c].astype("string"), categories=cats[c])
    for c in d.columns:
        if c not in CATS and c not in ("txn_id", "bank_id", "account_id", "month", "part") and d[c].dtype == object:
            d[c] = pd.to_numeric(d[c], errors="coerce").astype("float64")
    return d


CK = f"{OUT}/_score_ckpt"; os.makedirs(CK, exist_ok=True)
for f in files:
    dst = f"{CK}/{os.path.basename(f)}"
    if os.path.exists(dst):
        print("skip (done)", os.path.basename(f), flush=True); continue
    te = prep(pd.read_parquet(f, filters=[("part", "==", "test")]))
    sc = np.mean([m.predict(te[X], num_iteration=m.best_iteration or None, num_threads=TH) for m in models], axis=0)
    pd.DataFrame({"txn_id": te.txn_id.values, "score": sc}).to_parquet(dst + ".tmp", index=False); os.replace(dst + ".tmp", dst)
    print("scored", os.path.basename(f), len(te), round(time.time() - t0), "s", flush=True)
    del te

c = duckdb.connect(); c.execute("SET memory_limit='4GB'; SET threads=4; SET temp_directory='C:/fih_tmp'")
c.execute(f"copy (select txn_id, score from read_parquet('{CK}/t2_*.parquet')) to '{OUT}/submission_D1_task2_fraud_transactions.csv' (header)")
rows, dups = c.execute(f"select count(*), count(*) - count(distinct txn_id) from read_parquet('{CK}/t2_*.parquet')").fetchone()
c.execute(f"""copy (select s.session_id, coalesce(max(sub.score), 0) score from read_csv('{D3}/sample_submission_payment_sessions.csv', header=true) s
   left join read_parquet('{D3}/devices/session_txn/*.parquet') st using(session_id) left join read_parquet('{CK}/t2_*.parquet') sub using(txn_id) group by 1)
   to '{OUT}/submission_D3_task1_payment_sessions.csv' (header)""")
d3 = c.execute(f"select count(*), count(*) filter (where score > 0) from read_csv('{OUT}/submission_D3_task1_payment_sessions.csv', header=true)").fetchone()
rep = json.load(open(f"{OUT}/t2_report.json")) if os.path.exists(f"{OUT}/t2_report.json") else {}
rep.update({"picked": "bag3", "valid_ap_weighted_picked": 0.6576, "valid_ap_weighted_single": 0.4846, "valid_auc_weighted_picked": 0.9988,
            "task2_rows": int(rows), "task2_dup_ids": int(dups), "d3_sessions": int(d3[0]), "d3_with_scored_txn": int(d3[1]),
            "note": "scored from saved models after the 01:30 reboot"})
json.dump(rep, open(f"{OUT}/t2_report.json", "w"), indent=1)
print("T2 DONE", json.dumps({k: rep[k] for k in ["valid_ap_weighted_picked", "task2_rows", "task2_dup_ids", "d3_sessions", "d3_with_scored_txn"]}), flush=True)
