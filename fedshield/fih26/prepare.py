"""Build FIH26 serving artefacts: scores per account for the holdout date (T3, outcomes known) and "today" (T4),
from each trained model; per-bank thresholds from each bank's own validation slice; per-bank typical values;
feature rows for the top alerts (for reason codes); and one summary.json with the evaluation results.

    python -m fedshield.fih26.prepare [--contract DIR] [--models DIR] [--top 3000] [--today T5]

--today names the contract snapshot served as "today" (key T4 in the app, 31 Dec 2025). The v2 contract has two
scored dates, T5 (31 Dec 2025) and T6 (31 Mar 2026); T5 is the same calendar date as the v1 contract's T4.

Reads the frozen contract (never rebuilds features) and the models saved by the FIH26 NB1/NB2/NB3 runs.
"""
import argparse
import json
import pickle
import shutil
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from fedshield.config import FIH26_CONTRACT, FIH26_MODELS, FIH26_SERVE
from fedshield.eval.metrics import pick_threshold
from fedshield.fih26 import BANKS, METRIC_BANK, SNAPS

KEY = ["account_id", "snap"]
SHOW = ["sum_cr_30", "sum_dr_30", "sum_cr_180", "sum_dr_180", "n_cr_30", "n_dr_30", "ncp_in_90", "ncp_out_90",
        "passthrough_48h_share", "peak_day_share", "night_share", "round_1k_share", "near_threshold_share", "acct_age_days",
        "n_sessions_180", "n_devices_180", "n_mobile_changes", "n_alerts_before_T", "n_payees_shared_with_prior_mules",
        "net_n_other_banks_pan", "net_n_other_banks_mobile", "net_max_payee_n_banks"]


def load(contract, rows_sql):
    sp = pd.read_parquet(contract / "splits.parquet")
    keep = sp.query(rows_sql)[KEY]
    f = duckdb.sql(f"select f.* from read_parquet('{contract}/features.parquet') f semi join keep using(account_id, snap)").df()
    trk = sp[(sp.fold >= 0) & ~sp.is_val][KEY]
    for c in [c for c in f.columns if c not in ("account_id", "snap", "bank") and not pd.api.types.is_numeric_dtype(f[c])]:
        # identical encoding to training: categories = sorted distinct values on all training rows
        vals = duckdb.sql(f'select distinct "{c}"::varchar v from read_parquet(\'{contract}/features.parquet\') f '
                          f'semi join trk using(account_id, snap) where "{c}" is not null').df().v
        f[c] = pd.Categorical(f[c].astype("string"), categories=sorted(vals.astype(str))).codes.astype("float64")
        f.loc[f[c] < 0, c] = np.nan
    f["bank_code"] = f.bank.map({b: i for i, b in enumerate(sorted(BANKS))}).astype("float64")   # same as training
    lab = pd.read_parquet(contract / "labels.parquet", columns=KEY + ["y"])
    return f.merge(sp[KEY + ["is_val", "is_holdout", "is_test"]], on=KEY).merge(lab, on=KEY, how="left")


def predict(m, df):
    X = df[m["features"]].to_numpy(np.float32)
    if m["kind"] == "local":   # each bank's own model scores only that bank's accounts
        out = np.full(len(df), np.nan)
        for b, mb in m["banks"].items():
            i = (df.bank == b).to_numpy()
            if i.any():
                out[i] = mb.predict_proba(X[i])
        return out
    return m["model"].predict_proba(X)


def metrics_table(models_dir):
    """Holdout results per bank and model from the NB1/NB2/NB3 metric files (common schema)."""
    rows = []
    for p in [models_dir / "nb23" / "metrics_nb23.json", models_dir / "nb1" / "metrics_nb1.json", models_dir / "nb1" / "metrics_nb1_r2_lr.json"]:
        if p.exists():
            rows.append(pd.read_json(p))
    if not rows:
        return {}
    m = pd.concat(rows)
    m = m[(m.split == "holdout") & m.metric.isin(["auprc", "auprc_ci_lo", "auprc_ci_hi", "auc", "recall_at_5pct", "recall_at_1pct",
                                                 "precision_at_5pct", "precision", "recall"])]
    out = {}
    for (model, bank), g in m.groupby(["model", "bank"]):
        out.setdefault(bank, {})[model] = {k: (None if pd.isna(v) else float(v)) for k, v in zip(g.metric, g.value)}
    return out


def main(contract=FIH26_CONTRACT, models_dir=FIH26_MODELS, out=FIH26_SERVE, top=3000, today="T4"):
    contract, models_dir, out = Path(contract), Path(models_dir), Path(out)
    out.mkdir(parents=True, exist_ok=True); (out / "models").mkdir(exist_ok=True)
    M = {}
    for name, p in [("L", models_dir / "nb23/models/L.pkl"), ("F", models_dir / "nb23/models/F.pkl"),
                    ("FP", models_dir / "nb23/models/FP.pkl"), ("R1", models_dir / "nb1/models/R1.pkl")]:
        if p.exists():
            M[name] = pickle.load(open(p, "rb")); shutil.copy(p, out / "models" / f"{name}.pkl")
    assert "F" in M, f"federated model not found under {models_dir}/nb23/models"
    df = load(contract, "is_val or is_holdout or is_test")
    if today != "T4":   # serve one scored date as "today" (key T4); other scored dates are not served
        df["snap"] = df.snap.astype(str)
        df = df[~df.is_test | (df.snap == today)].copy()
        df.loc[df.snap == today, "snap"] = "T4"
    print("rows", len(df), "models", list(M), flush=True)
    for k, m in M.items():
        df[f"score_{k}"] = predict(m, df).astype("float32")
    # per-bank thresholds from each bank's own validation slice (never pooled across banks)
    thr = {}
    va = df[df.is_val]
    for b in BANKS:
        g = va[va.bank == b]
        # F1-best threshold on the bank's own validation slice, but never alerting on more than 1% of its
        # accounts: with few validation mules (Deccan) the F1 optimum is unstable and can flood the queue
        thr[b] = {k: float(max(pick_threshold(g[f"score_{k}"].to_numpy(), g.y.to_numpy(int)),
                               np.quantile(g[f"score_{k}"].to_numpy(), 0.99))) for k in M}
    feats = sorted(set().union(*[m["features"] for m in M.values()]))
    medians = {b: {c: (None if pd.isna(v) else float(v)) for c, v in va[va.bank == b][feats].median().items()} for b in BANKS}
    ev = df[df.is_holdout | df.is_test].copy()
    ev["snap"] = ev.snap.astype(str)
    for k in M:      # percentile rank inside the bank and date: "riskier than x% of your accounts"
        ev[f"pct_{k}"] = ev.groupby(["bank", "snap"])[f"score_{k}"].rank(pct=True).astype("float32")
    cols = KEY + ["bank", "y"] + [f"score_{k}" for k in M] + [f"pct_{k}" for k in M]
    ev[cols].to_parquet(out / "scores.parquet", index=False)
    # full feature rows for the riskiest accounts per bank and date (reason codes are computed on demand)
    ev["risk"] = ev[[f"score_{k}" for k in M if k != "R1"]].max(axis=1)
    topr = ev.sort_values("risk", ascending=False).groupby(["bank", "snap"]).head(top)
    topr[KEY + ["bank"] + feats].to_parquet(out / "features_top.parquet", index=False)
    fd = pd.read_csv(contract / "feature_dict.csv")
    summ = {
        "snapshots": SNAPS, "models": list(M), "thresholds": thr, "medians": medians,
        "feature_dict": fd[["name", "family", "typology", "scope", "headline"]].to_dict("records"),
        "show": [c for c in SHOW if c in feats],
        "manifest": {k: v for k, v in json.load(open(contract / "manifest.json")).items() if k in ("feature_version", "holdout_hash", "val_hash", "rows")},
        "banks": {}, "metrics": metrics_table(models_dir),
    }
    for b, prof in BANKS.items():
        g = ev[ev.bank == b]
        h, t = g[g.snap == "T3"], g[g.snap == "T4"]
        summ["banks"][b] = {**prof, "metric_key": METRIC_BANK[b], "accounts_T3": int(len(h)), "mules_T3": int(h.y.fillna(0).sum()),
                            "accounts_T4": int(len(t)),
                            "alerts_T4": {k: int((t[f"score_{k}"] >= thr[b][k]).sum()) for k in M}}
    for name, p in [("comparison", models_dir / "nb23/comparison_nb23.csv"), ("psi_coverage", models_dir / "nb23/psi_coverage.csv"),
                    ("psi_demo", models_dir / "nb23/psi_demo.csv")]:
        if p.exists():
            summ[name] = json.loads(pd.read_csv(p).to_json(orient="records"))
    rl = models_dir / "nb23/run_log_nb23.json"
    if rl.exists():
        summ["run_log"] = {k: v for k, v in json.load(open(rl)).items() if k in ("psi_demo", "fed_config", "sample")}
    (out / "summary.json").write_text(json.dumps(summ, indent=1, default=str), encoding="utf-8")
    print("written", out, {b: summ["banks"][b]["alerts_T4"] for b in BANKS}, flush=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--contract", default=str(FIH26_CONTRACT)); a.add_argument("--models", default=str(FIH26_MODELS))
    a.add_argument("--out", default=str(FIH26_SERVE)); a.add_argument("--top", type=int, default=3000)
    a.add_argument("--today", default="T4", help="contract snapshot served as today (T4 for the v1 contract, T5 for v2)")
    x = a.parse_args(); main(x.contract, x.models, x.out, x.top, x.today)
