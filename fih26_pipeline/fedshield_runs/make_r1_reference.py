"""Pooled reference (R1) for the FedShield comparison: the pooled mule ensemble's T3 holdout scores, in the
nb1 file layout the FedShield app and nb23 merge expect (predictions_R1.parquet + metrics_nb1.json).
    python make_r1_reference.py ENS_HOLDOUT_PREDS OUT_NB1_DIR"""
import json
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

METRIC_BANK = {"BNK_1HVW7FN4W8": "A_Sahyadri", "BNK_39NSYXAQ6V": "B_Meridian", "BNK_3KC40AK69X": "C_Unnati",
               "BNK_0D317PCJEW": "D_Deccan", "BNK_1DKTCR5W5B": "E_Swift"}
src, out = sys.argv[1], sys.argv[2]
e = pd.read_parquet(src)[["account_id", "snap", "bank_id", "y", "ens"]]
e = e[e.snap == "T3"]
pd.DataFrame({"account_id": e.account_id, "snap": e.snap, "bank": e.bank_id, "y": e.y, "p": e.ens, "model": "R1", "split": "holdout"}) \
  .to_parquet(f"{out}/predictions_R1.parquet", index=False)
rows = []
for b, g in list(e.groupby("bank_id")) + [("ALL", e)]:   # per bank, then all banks together
    y, p = g.y.to_numpy(int), g.ens.to_numpy()
    o = np.argsort(-p); n = len(p)
    top = lambda q: o[: max(1, int(round(q * n)))]
    m = {"auprc": average_precision_score(y, p), "auc": roc_auc_score(y, p),
         "recall_at_1pct": y[top(0.01)].sum() / max(1, y.sum()), "recall_at_5pct": y[top(0.05)].sum() / max(1, y.sum()),
         "precision_at_5pct": y[top(0.05)].mean(), "positives": int(y.sum()), "n": n}
    rows += [{"model": "R1", "setting": "pooled", "features_scope": "network", "encodings_scope": "pooled", "feature_version": "v1",
              "bank": METRIC_BANK.get(b, b), "split": "holdout", "metric": k, "value": float(v)} for k, v in m.items()]
json.dump(rows, open(f"{out}/metrics_nb1.json", "w"), indent=1)
print("R1 reference written", len(e), "rows;", {r["bank"]: round(r["value"], 4) for r in rows if r["metric"] == "auprc"})
