"""Shared helpers for NB1 (pooled), NB2 (local), NB3 (federated): load the frozen contract, build per-bank Bank objects,
shared bin edges (plan_master V16), metrics with bootstrap CIs in the common schema. Never rebuilds features/splits/labels."""
import os, sys, json, glob
import numpy as np, pandas as pd
FS_ROOT = os.environ.get("FEDSHIELD_SRC", "D:/FedShield")
if FS_ROOT not in sys.path: sys.path.insert(0, FS_ROOT)
from sklearn.metrics import average_precision_score, roc_auc_score, brier_score_loss
from fedshield.fl.federation import Bank, FedConfig, federate
from fedshield.fl.gbdt import GBDTParams, local_quantiles
from fedshield.eval.metrics import pick_threshold, scores

KEY = ["account_id", "snap"]
BANK_NAME = {"BNK_1HVW7FN4W8": "A_Sahyadri", "BNK_39NSYXAQ6V": "B_Meridian", "BNK_3KC40AK69X": "C_Unnati",
             "BNK_0D317PCJEW": "D_Deccan", "BNK_1DKTCR5W5B": "E_Swift"}

def load_config(path=os.environ.get("FIH_CONFIG", "D:/datasets/project/fedshield_config.yaml")):
    import yaml
    cfg = yaml.safe_load(open(path))
    return cfg, GBDTParams(**cfg["gbdt_params"])

def load_contract(shared, sample="final"):
    sp = pd.read_parquet(f"{shared}/splits.parquet")
    lab = pd.read_parquet(f"{shared}/labels.parquet")
    fd = pd.read_csv(f"{shared}/feature_dict.csv")
    man = json.load(open(f"{shared}/manifest.json"))
    ts = pd.read_parquet(f"{shared}/train_sample_{sample}.parquet")
    # keep only rows a model uses (train sample, val, holdout): ~1/3 of memory on the full data; test rows are scored separately
    keep = sp[sp.is_val | sp.is_holdout][KEY]
    keep = pd.concat([keep, ts[KEY]]).drop_duplicates()
    import duckdb
    f = duckdb.sql(f"select f.* from read_parquet('{shared}/features.parquet') f semi join keep k using(account_id, snap)").df()
    df = f.merge(sp[KEY + ["fold", "is_val", "is_holdout", "is_test", "new_cust_after_T2"]], on=KEY).merge(lab[KEY + ["y"]], on=KEY)
    # category codes fitted on ALL training rows (folds 0-3, not only the sample), applied unchanged elsewhere
    trk = sp[(sp.fold >= 0) & ~sp.is_val][KEY]
    for c in [c for c in f.columns if c not in ("account_id", "snap", "bank") and not pd.api.types.is_numeric_dtype(f[c])]:
        vals = duckdb.sql(f'select distinct "{c}"::varchar v from read_parquet(\'{shared}/features.parquet\') f semi join trk using(account_id, snap) where "{c}" is not null').df().v
        cats = pd.Index(sorted(vals.astype(str)))
        df[c] = pd.Categorical(df[c].astype("string"), categories=cats).codes.astype("float64")
        df.loc[df[c] < 0, c] = np.nan
    df["bank_code"] = df.bank.map({b: i for i, b in enumerate(sorted(BANK_NAME))}).astype("float64")
    df = df.merge(ts[KEY + ["w"]].assign(in_sample=True), on=KEY, how="left")
    df["in_sample"] = df.in_sample.fillna(False).astype(bool)
    return df, fd, man

def feature_list(fd, df, scope="local", headline=True):
    m = fd.scope.isin(["local"] if scope == "local" else ["local", "network"])
    if headline: m &= fd.headline
    return [c for c in fd[m].name if c in df.columns]

def shared_edges(banks, n_bins):
    """Per-bank quantile sketches averaged only over banks with observed values (fixes all-NaN columns, V16).
    Exchanges exactly what federate() already exchanges: per-bank quantiles."""
    qs = [local_quantiles(b.X, n_bins) for b in banks]; sizes = np.array([len(b.X) for b in banks], float)
    F = banks[0].X.shape[1]; edges = []
    for j in range(F):
        cols = [(q[:, j], s) for q, s in zip(qs, sizes) if not np.all(np.isnan(q[:, j]))]
        if not cols: edges.append(np.array([0.0])); continue
        w = np.array([s for _, s in cols]); w = w / w.sum()
        e = np.sum([wi * q for (q, _), wi in zip(cols, w)], axis=0)
        edges.append(np.unique(np.sort(e)))
    return edges

def make_banks(df, feats, assert_own=True):
    banks = []
    for b in sorted(df.bank.unique()):
        tr = df[(df.bank == b) & df.in_sample]
        va = df[(df.bank == b) & df.is_val]
        if assert_own:
            assert (tr.bank == b).all() and (va.bank == b).all(), "privacy: bank holds foreign rows"
        banks.append(Bank(b, tr[feats].to_numpy(np.float32), tr.y.to_numpy(int), tr.w.to_numpy(float),
                          va[feats].to_numpy(np.float32), va.y.to_numpy(int)))
    return banks

def boot_ci(y, p, n=1000, seed=42):
    rng = np.random.RandomState(seed); pos, neg = np.where(y == 1)[0], np.where(y == 0)[0]
    if len(pos) == 0: return (np.nan, np.nan)
    v = [average_precision_score(np.r_[np.ones(len(pos)), np.zeros(len(neg))],
                                 np.r_[p[rng.choice(pos, len(pos))], p[rng.choice(neg, len(neg))]]) for _ in range(n)]
    return float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))

def metric_rows(model, setting, scope, version, split, bank, y, p, thr, ci=True):
    s = scores(p, y, thr); s5 = scores(p, y, thr, k_frac=0.05)
    k = max(1, int(round(0.05 * len(p)))); s["recall_at_5pct"] = float(y[np.argsort(-p)[:k]].sum() / max(y.sum(), 1))
    k1 = max(1, int(round(0.01 * len(p)))); s["recall_at_1pct"] = float(y[np.argsort(-p)[:k1]].sum() / max(y.sum(), 1))
    s["precision_at_5pct"] = s5["precision_at_5pct"]; s["brier"] = float(brier_score_loss(y, np.clip(p, 0, 1)))
    if ci and y.sum() > 0:
        lo, hi = boot_ci(y, p); s["auprc_ci_lo"], s["auprc_ci_hi"] = lo, hi
    return [{"model": model, "setting": setting, "features_scope": scope, "encodings_scope": "none", "feature_version": version,
             "bank": bank, "split": split, "metric": k_, "value": v} for k_, v in s.items()]
