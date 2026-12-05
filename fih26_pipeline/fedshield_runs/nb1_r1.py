"""NB1 R1 (pooled reference): FedShield run_central on all banks' training-sample rows, LOCAL-scope headline features,
shared edges, fixed weights. Threshold per bank on its val slice (primary) + global (comparison). Holdout scored once.
Also the 'with liens' secondary row.  python -I nb1_r1.py [shared_dir]  (FedShield venv)"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from fs_common import *
from fedshield.experiments.common import run_central

SHARED = sys.argv[1] if len(sys.argv) > 1 else "D:/datasets/work/dev/shared/v1"
OUTD = SHARED.replace("shared/v1", "nb1"); os.makedirs(OUTD, exist_ok=True)
SAMPLE = "dev" if "/dev/" in SHARED else "final"
cfg, P = load_config()
df, fd, man = load_contract(SHARED, sample=SAMPLE)
VER = man["feature_version"]; rows = []; preds = []; log = {"holdout_hash": man["holdout_hash"], "val_hash": man["val_hash"], "sample": SAMPLE}
holdout_looks = []

def run(name, feats):
    t0 = time.time()
    banks = make_banks(df, feats)
    E = shared_edges(banks, P.n_bins)
    model = run_central(banks, P, feats, edges=E)
    import pickle; os.makedirs(f"{OUTD}/models", exist_ok=True)
    pickle.dump({"kind": "pooled", "features": feats, "model": model, "feature_version": VER}, open(f"{OUTD}/models/{name}.pkl", "wb"))
    log[name] = {"train_rows": int(sum(len(b.X) for b in banks)), "n_features": len(feats), "fit_s": round(time.time() - t0, 1)}
    va, ho = df[df.is_val], df[df.is_holdout]
    pva = model.predict_proba(va[feats].to_numpy(np.float32)); pho = model.predict_proba(ho[feats].to_numpy(np.float32))
    holdout_looks.append(name)
    thr_global = pick_threshold(pva, va.y.to_numpy(int))
    thr_bank = {b: pick_threshold(pva[(va.bank == b).to_numpy()], va.y.to_numpy(int)[(va.bank == b).to_numpy()]) for b in sorted(df.bank.unique())}
    # overall (global threshold = comparison only) + per bank (own threshold = primary)
    rows.extend(metric_rows(name, "pooled", "local", VER, "val", "ALL", va.y.to_numpy(int), pva, thr_global, ci=False))
    rows.extend(metric_rows(name, "pooled", "local", VER, "holdout", "ALL", ho.y.to_numpy(int), pho, thr_global))
    for b in sorted(df.bank.unique()):
        m = (ho.bank == b).to_numpy()
        rows.extend(metric_rows(name, "pooled", "local", VER, "holdout", BANK_NAME[b], ho.y.to_numpy(int)[m], pho[m], thr_bank[b]))
    nc = ho.new_cust_after_T2.to_numpy()
    rows.extend(metric_rows(name, "pooled", "local", VER, "holdout_new_cust_after_T2", "ALL", ho.y.to_numpy(int)[nc], pho[nc], thr_global))
    preds.append(pd.DataFrame({"account_id": ho.account_id, "snap": ho.snap, "bank": ho.bank, "y": ho.y, "p": pho, "model": name, "split": "holdout"}))
    preds.append(pd.DataFrame({"account_id": va.account_id, "snap": va.snap, "bank": va.bank, "y": va.y, "p": pva, "model": name, "split": "val"}))
    gain = pd.Series(model.feature_gain(), index=feats) if hasattr(model, "feature_gain") else None
    json.dump({"global": thr_global, "per_bank": thr_bank}, open(f"{OUTD}/threshold_{name}.json", "w"), indent=1)
    return model, gain

m1, g1 = run("R1", feature_list(fd, df, "local", headline=True))
m1l, _ = run("R1_with_liens", feature_list(fd, df, "local", headline=False))
if g1 is not None: g1.sort_values(ascending=False).to_csv(f"{OUTD}/feature_importance_R1.csv", header=["gain"])
met = pd.DataFrame(rows); met.to_json(f"{OUTD}/metrics_nb1.json", orient="records", indent=1)
pd.concat(preds).to_parquet(f"{OUTD}/predictions_R1.parquet", index=False)
log["holdout_looks"] = holdout_looks
json.dump(log, open(f"{OUTD}/run_log_R1.json", "w"), indent=1)
show = met[(met.metric.isin(["auprc", "auprc_ci_lo", "auprc_ci_hi", "auc", "recall_at_5pct"])) & (met.split != "val")]
print(show.pivot_table(index=["model", "split", "bank"], columns="metric", values="value").round(4).to_string())
print(json.dumps(log, indent=1))
