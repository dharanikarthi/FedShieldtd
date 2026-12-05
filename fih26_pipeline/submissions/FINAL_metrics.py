"""Final metric sheet for every task, on the data we can score (test labels are hidden):
D1 T1 = T3 out-of-time holdout; D1 T2 = July 2025 validation (weighted to a full month); D4 = Aug-Sep 2024 out-of-time;
S5 = holdouts from s5_report.json + report-linking train F1. For ranking tasks: AP, ROC AUC, and precision / recall / F1
at (a) the best-F1 cut-off and (b) the top 1% and top 5% of scores."""
import json, os
import numpy as np, pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score, precision_recall_curve
OUT = "D:/datasets/work/FINAL/final_metrics.json"; R = {}
def sheet(y, p, w=None):
    y = np.asarray(y).astype(int); p = np.asarray(p, float); w = None if w is None else np.asarray(w, float)
    d = {"rows": int(len(y)), "positives": int(y.sum()), "AP": round(average_precision_score(y, p, sample_weight=w), 4),
         "ROC_AUC": round(roc_auc_score(y, p, sample_weight=w), 4)}
    pr, rc, th = precision_recall_curve(y, p, sample_weight=w)
    f1 = 2 * pr * rc / np.maximum(pr + rc, 1e-12); i = int(np.nanargmax(f1[:-1]))
    d["best_F1"] = {"F1": round(float(f1[i]), 4), "precision": round(float(pr[i]), 4), "recall": round(float(rc[i]), 4)}
    ww = np.ones(len(y)) if w is None else w
    o = np.argsort(-p); cw = np.cumsum(ww[o]); tot = ww.sum(); pos = (ww * y).sum()
    for q in (0.01, 0.05):
        k = np.searchsorted(cw, q * tot) + 1; tp = (ww[o][:k] * y[o][:k]).sum(); pk, rk = tp / cw[k - 1], tp / pos
        d[f"top_{int(q*100)}pct"] = {"precision": round(float(pk), 4), "recall": round(float(rk), 4), "F1": round(float(2 * pk * rk / max(pk + rk, 1e-12)), 4)}
    return d
def get(path, f):
    if os.path.exists(path):
        try: return f(path)
        except Exception as e: return {"error": str(e)[:200]}
    return "not produced yet"
R["D1_task1_mule_accounts (T3 holdout, model only)"] = get("D:/datasets/work/win/full/ens_v2_holdout_preds.parquet" if os.path.exists("D:/datasets/work/win/full/submission_ENS_v2.csv") and os.path.exists("D:/datasets/work/win/full/ens_v2_holdout_preds.parquet") else "D:/datasets/work/win/full/ens_holdout_preds.parquet", lambda p: (lambda d: {**sheet(d.y, d.ens),
    "per_bank_AP": {b: round(average_precision_score(g.y, g.ens), 4) for b, g in d.groupby("bank_id") if g.y.sum() > 0}})(pd.read_parquet(p)))
R["D1_task2_fraud_txns (Jul-2025 validation, month-weighted)"] = get("D:/datasets/work/t2/full_out/t2_valid_preds_final.parquet" if os.path.exists("D:/datasets/work/t2/full_out/t2_valid_preds_final.parquet") else "D:/datasets/work/t2/full_out/t2_valid_preds.parquet", lambda p: (lambda d: sheet(d.y, d.p, d.w))(pd.read_parquet(p)))
R["D4_task1_loan_default (Aug-Sep 2024 out-of-time)"] = get("D:/datasets/work/d4/out/d4_oot_preds.parquet", lambda p: (lambda d: sheet(d.y, d.p))(pd.read_parquet(p)))
R["D4_cv"] = get("D:/datasets/work/d4/out/d4_report.json", lambda p: json.load(open(p))["base"])
R["S5 (holdouts)"] = get("D:/datasets/work/s5/out/s5_report.json", lambda p: {k: {kk: vv for kk, vv in v.items() if kk != "top"} if isinstance(v, dict) else v for k, v in json.load(open(p)).items()})
R["submission_checks"] = get("D:/datasets/work/FINAL/checks.json", lambda p: json.load(open(p)))
json.dump(R, open(OUT, "w"), indent=1, default=str); print(json.dumps(R, indent=1, default=str))
