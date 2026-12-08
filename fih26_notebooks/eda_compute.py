"""Compute the EDA aggregates used by build_notebooks.py and cache them in _eda_cache/.

Aggregates only, with no raw rows. DuckDB memory_limit is 6GB. Feature-level stats use a seeded
sample of 300,000 labelled rows. Run with D:/FedShield/.venv/Scripts/python.exe.
"""
import json
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

R = Path("D:/datasets")
S = R / "work/full/shared/v1"
RAW = R / "archive (8)"
C = R / "notebooks_fih26/_eda_cache"
C.mkdir(exist_ok=True)
con = duckdb.connect()
con.sql("SET memory_limit='6GB'; SET threads=6; SET preserve_insertion_order=false")
TIMES = {}


def q(name, sql):
    if (C / f"{name}.parquet").exists():
        return pd.read_parquet(C / f"{name}.parquet")
    t = time.time()
    df = con.sql(sql).df()
    df.to_parquet(C / f"{name}.parquet")
    TIMES[name] = round(time.time() - t, 1)
    print(name, df.shape, TIMES[name], "s", flush=True)
    return df


# 1. coverage and base rate per bank x snapshot
q("coverage", f"""
select s.bank_id, s.snap, count(*) n, sum(s.is_holdout::int) n_holdout, sum(s.is_test::int) n_test, sum(s.is_val::int) n_val,
       sum(l.y) pos, avg(l.y) base_rate, count(distinct s.group_id) rings
from '{S}/splits.parquet' s left join '{S}/labels.parquet' l using (account_id, snap)
group by all order by all""")

# 2. mule flag timing
q("flags_month", f"""
select regexp_extract(filename, 'mule_flags_(BNK_\\w+)\\.parquet', 1) bank_id, date_trunc('month', flag_date) m, source, count(*) n
from read_parquet('{RAW}/labels_train/mule_flags_*.parquet', filename=true) group by all order by all""")

# 3. transaction volume by bank x month x channel (all 454M rows, aggregate only)
q("txn_month_channel", f"""
select bank_id, month, channel_std, dc, count(*) n, sum(amount) amt
from read_parquet('{RAW}/transactions_*/*/*.parquet', hive_partitioning=1)
group by all""")

# 4. amount distribution: mules (ever flagged) vs others, 3% Bernoulli sample of transactions
q("amount_hist", f"""
with m as (select distinct account_id from read_parquet('{RAW}/labels_train/mule_flags_*.parquet')),
t as (select account_id, amount, dc from (select * from read_parquet('{RAW}/transactions_*/*/*.parquet') using sample 3% (bernoulli, 7))
      where amount > 0 and not coalesce(is_system_entry, false))
select (m.account_id is not null) is_mule, dc, floor(log10(amount) * 10) / 10 bin, count(*) n
from t left join m using (account_id) group by all""")

# 5. feature sample: 300k labelled rows (all positives in the sample frame are kept by stratification)
fd = pd.read_csv(S / "feature_dict.csv")
imp = pd.read_csv(R / "work/full/nb1/feature_importance_R1.csv", index_col=0)
top = [f for f in imp.index if f in set(fd.name)][:12]
cols = list(fd.name)
t = time.time()
samp = con.sql(f"""
with j as (select f.*, l.y from '{S}/features.parquet' f join '{S}/labels.parquet' l using (account_id, snap) where l.y is not null)
select * exclude (account_id) from (
  select * from j where y = 1
  union all
  select * from (select * from j where y = 0) using sample reservoir(296000 rows) repeatable (11))
""").df()
TIMES["feature_sample"] = round(time.time() - t, 1)
print("sample", samp.shape, TIMES["feature_sample"], flush=True)
bank_map = {"BNK_1HVW7FN4W8": "Sahyadri", "BNK_39NSYXAQ6V": "Meridian", "BNK_3KC40AK69X": "Unnati", "BNK_0D317PCJEW": "Deccan", "BNK_1DKTCR5W5B": "Swift"}
def num_(x):
    if pd.api.types.is_bool_dtype(x) or pd.api.types.is_numeric_dtype(x):
        return x.astype(float)
    c = x.astype("category").cat.codes.astype(float)
    return c.where(c >= 0)


samp["bank"] = samp.bank.map(bank_map).fillna(samp.bank)

# 5a. missingness by family x bank
num = [c for c in cols if c in samp.columns]
miss = samp[num].isna().groupby(samp.bank).mean().T
miss["family"] = fd.set_index("name").family.reindex(miss.index).values
miss.groupby("family").mean().to_parquet(C / "missing_family_bank.parquet")

# 5b. top-feature histograms by label (quantile bins on log1p, aggregates only) + separation stats
rows, sep = [], []
from sklearn.metrics import roc_auc_score
for f in top:
    x = num_(samp[f])
    ok = x.notna()
    v = np.sign(x[ok]) * np.log1p(np.abs(x[ok]))
    edges = np.unique(np.nanquantile(v, np.linspace(0, 1, 31)))
    for lab in (0, 1):
        h, _ = np.histogram(v[samp.y[ok] == lab], bins=edges)
        for i, n in enumerate(h):
            rows.append({"feature": f, "y": lab, "lo": edges[i], "hi": edges[i + 1], "n": int(n)})
    a = roc_auc_score(samp.y[ok], x[ok]) if samp.y[ok].nunique() == 2 else np.nan
    sep.append({"feature": f, "auc_single": a, "mean_mule": x[samp.y == 1].mean(), "mean_other": x[samp.y == 0].mean(),
                "median_mule": x[samp.y == 1].median(), "median_other": x[samp.y == 0].median(), "missing": 1 - ok.mean()})
pd.DataFrame(rows).to_parquet(C / "top_hist.parquet")
pd.DataFrame(sep).to_parquet(C / "top_sep.parquet")

# 5c. correlation (Spearman) among top features
samp[top].apply(num_).corr(method="spearman").to_parquet(C / "top_corr.parquet")

# 6. drift T1 -> T3 (PSI on deciles of T1), on a separate 300k sample incl. T3
d = con.sql(f"""select * from (select snap, {', '.join(top)} from '{S}/features.parquet' where snap in ('T1','T3'))
                using sample reservoir(300000 rows) repeatable (5)""").df()
dr = []
for f in [c for c in fd.name if fd.set_index('name').scope.get(c) != 'id'][:400]:
    pass
for f in top:
    a = num_(d.loc[d.snap == "T1", f]).dropna()
    b = num_(d.loc[d.snap == "T3", f]).dropna()
    e = np.unique(np.quantile(a, np.linspace(0, 1, 11)))
    if len(e) < 3:
        psi = 0.0
    else:
        e[0], e[-1] = -np.inf, np.inf
        pa = np.histogram(a, e)[0] / len(a) + 1e-6
        pb = np.histogram(b, e)[0] / len(b) + 1e-6
        psi = float(((pb - pa) * np.log(pb / pa)).sum())
    dr.append({"feature": f, "psi_T1_T3": psi, "median_T1": a.median(), "median_T3": b.median()})
pd.DataFrame(dr).to_parquet(C / "drift.parquet")
json.dump({"times_s": TIMES, "top": top, "sample_rows": len(samp), "sample_pos": int(samp.y.sum())}, open(C / "_meta.json", "w"), indent=1)
print("done", TIMES)
