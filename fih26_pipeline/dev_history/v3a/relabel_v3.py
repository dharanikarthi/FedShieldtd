"""Option A: v1 features + Kaggle v3 labels.  Writes D:/datasets/work/v3a/shared/v1 (features hard-linked from work/full).
Same label rule as nb0_splits.py: y = first mule flag in (T, T+6 months]; rows already flagged on/before T are dropped.
v3 labels stop at 2025-09-30, so the T3 (2025-06-30) holdout window is Jul-Sep 2025. Same train-sample rule/seed as nb0_contract.py."""
import glob, json, os, shutil
import numpy as np, pandas as pd

SRC = "D:/datasets/work/full/shared/v1"
OUT = "D:/datasets/work/v3a/shared/v1"
LAB = "D:/datasets/update_check/fih26-d1-core-banking/labels_train"
SEED, W_POS, NEG_RATIO = 42, 100.0, {"final": 10, "dev": 50}
CUTOFF = pd.Timestamp("2025-09-30")
os.makedirs(OUT, exist_ok=True)
for f in ["features.parquet", "features_raw.parquet", "feature_dict.csv", "leakage_log.csv", "data_card.md"]:
    dst = f"{OUT}/{f}"
    if not os.path.exists(dst):
        try: os.link(f"{SRC}/{f}", dst)
        except OSError: shutil.copy2(f"{SRC}/{f}", dst)

key = ["account_id", "snap"]
sp = pd.read_parquet(f"{SRC}/splits.parquet")
old = pd.read_parquet(f"{SRC}/labels.parquet")
mf = pd.concat([pd.read_parquet(p) for p in glob.glob(f"{LAB}/mule_flags_*.parquet")])
fd = mf.groupby("account_id").flag_date.min()
T = pd.to_datetime(sp["T"])
f = sp.account_id.map(fd)
drop = f.notna() & (f <= T)
y = (f.notna() & (f > T) & (f <= T + pd.DateOffset(months=6))).astype(float)
y[sp.is_test.to_numpy()] = np.nan
sp2 = sp[~drop].copy()
L = sp2[key + ["bank_id", "fold", "is_val", "is_holdout", "is_test"]].copy()
L["y"] = y[~drop].to_numpy()
L["sample_weight"] = np.where(L.y == 1, W_POS, 1.0)
L["suspect_label"] = False

rng = np.random.RandomState(SEED)
trn = L[(L.fold >= 0) & (L.fold != 4) & ~L.is_holdout & ~L.is_test]
samples = {}
for tag, r in NEG_RATIO.items():
    keep = (trn.y == 1) | (rng.rand(len(trn)) < 1.0 / r)
    s = trn[keep][key + ["bank_id", "y"]].copy()
    s["w"] = np.where(s.y == 1, W_POS, float(r))
    s.to_parquet(f"{OUT}/train_sample_{tag}.parquet", index=False)
    samples[tag] = {"rows": int(len(s)), "pos": int(s.y.sum())}
sp2.to_parquet(f"{OUT}/splits.parquet", index=False)
L[key + ["bank_id", "y", "sample_weight", "suspect_label"]].to_parquet(f"{OUT}/labels.parquet", index=False)
pf = L[~L.is_holdout & ~L.is_test].groupby(["bank_id", "fold"]).y.sum().unstack()
pf.to_csv(f"{OUT}/positives_per_fold.csv")
pd.DataFrame(columns=key + ["bank_id", "y", "reason"]).to_csv(f"{OUT}/suspect_labels.csv", index=False)

# comparison v1 vs v3 labels on the same rows
m = old.merge(L[key + ["y"]], on=key, suffixes=("_v1", "_v3"))
m = m.merge(sp[key + ["is_holdout", "is_test"]], on=key)
cmp = {}
for nm, g in [("train T1+T2", m[~m.is_holdout & ~m.is_test]), ("holdout T3", m[m.is_holdout])]:
    cmp[nm] = {"pos_v1": int(g.y_v1.sum()), "pos_v3": int(g.y_v3.sum()), "pos_both": int(((g.y_v1 == 1) & (g.y_v3 == 1)).sum())}
per_bank = L[~L.is_test].assign(part=np.where(L[~L.is_test].is_holdout, "holdout", "train")).groupby(["bank_id", "part"]).y.sum().unstack().astype(int)
man = json.load(open(f"{SRC}/manifest.json"))
man.update({"feature_version": "v1-features+v3-labels", "labels_source": "Kaggle FIH26 v3 (label cutoff 2025-09-30)",
            "holdout_label_window": "2025-07-01..2025-09-30", "rows_dropped_flagged_before_T": int(drop.sum()),
            "samples": samples, "label_comparison": cmp, "positives_per_bank": per_bank.to_dict()})
json.dump(man, open(f"{OUT}/manifest.json", "w"), indent=1, default=str)
print("dropped (flagged on/before T in v3):", int(drop.sum()))
print(json.dumps(cmp, indent=1)); print(per_bank.to_string()); print(samples)
print("every bank has holdout positives:", bool((per_bank["holdout"] > 0).all()), "| every bank x fold:", bool((pf > 0).all().all()))
