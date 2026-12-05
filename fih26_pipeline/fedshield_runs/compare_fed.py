"""Jury table: LOCAL vs FEDERATED vs FEDERATED+PSI (FedShield) vs POOLED ensemble, same features, same T3 holdout.
Gap closed = (setting - local) / (pooled - local), per bank and overall (AP)."""
import json, os, sys
import pandas as pd
sys.path.insert(0, "D:/datasets/work"); src = open("D:/datasets/work/FINAL_metrics.py").read(); exec(src[:src.index("def get")])
from sklearn.metrics import average_precision_score as ap
N = "D:/datasets/work/win/full/nb23"; E = "D:/datasets/work/win/full/ens_holdout_preds.parquet"
ens = pd.read_parquet(E)[["account_id", "snap", "bank_id", "y", "ens"]]
cols = {"POOLED (ensemble)": ens.rename(columns={"ens": "p"})}
for k, name in (("L", "LOCAL (each bank alone)"), ("F", "FEDERATED (FedShield)"), ("FP", "FEDERATED + PSI (FedShield)")):
    f = f"{N}/part_{k}_preds.parquet"
    if os.path.exists(f):
        d = pd.read_parquet(f); d = d[d.snap == "T3"]
        cols[name] = ens[["account_id", "snap", "bank_id", "y"]].merge(d[["account_id", "snap", "p"]], on=["account_id", "snap"], how="left").fillna({"p": 0})
out = {"overall": {k: sheet(v.y, v.p) for k, v in cols.items()}}
per = {}
for k, v in cols.items():
    per[k] = {b: round(ap(g.y, g.p), 4) for b, g in v.groupby("bank_id") if g.y.sum() > 0}
out["per_bank_AP"] = per
L, P = per.get("LOCAL (each bank alone)"), per["POOLED (ensemble)"]
if L:
    out["gap_closed_pct"] = {k: {b: round(100 * (per[k][b] - L[b]) / (P[b] - L[b]), 1) if P[b] != L[b] else None for b in P}
                             for k in per if k.startswith("FEDERATED")}
json.dump(out, open("D:/datasets/work/FINAL/fed_vs_pooled.json", "w"), indent=1, default=str)
print(json.dumps(out, indent=1, default=str))
