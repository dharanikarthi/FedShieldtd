"""NB0 steps 4-6: snapshots, labels, grouping, folds (G1a). Runs on D5 (SAMPLE_MODE) or D1 (full).
Usage: python -I nb0_splits.py [--full]"""
import sys, os, json, time, glob, hashlib
import numpy as np, pandas as pd, duckdb

FULL = "--full" in sys.argv
ROOT = os.environ.get("FIH_ROOT", "D:/datasets")
KAGGLE = os.path.exists("/kaggle/input")
def find(slug_part, local):
    if KAGGLE:
        c = [p for p in glob.glob("/kaggle/input/*") if slug_part in p]
        return c[0]
    return f"{ROOT}/{local}"
D1 = find("d1-core", "archive (8)") if FULL else find("d5-lite", "archive (5)")
D3 = find("d3-digital", "archive (7)") if FULL else D1
OUT = ("/kaggle/working/shared/v1" if KAGGLE else f"{ROOT}/work/{'full' if FULL else 'dev'}/shared/v1")
OUT = os.environ.get("FIH_OUT") or OUT
os.makedirs(OUT, exist_ok=True)
ACC_SRC = "(select * from '" + D1 + "/customers/accounts_snapshot.parquet'" + (" union all by name select * from '" + D1 + "/customers/accounts_opened_after_snapshot.parquet'" if os.path.exists(D1 + '/customers/accounts_opened_after_snapshot.parquet') else '') + ")"

SEED, K, VAL_FOLD = 42, 5, 4
SNAP = {"T1": "2024-09-30", "T2": "2024-11-30", "T3": "2025-05-31", "T5": "2025-12-31", "T6": "2026-03-31"}
ROLE = {"T1": "train", "T2": "train", "T3": "holdout", "T5": "test", "T6": "test"}
c = duckdb.connect(); c.execute("SET memory_limit='" + os.environ.get('FIH_MEM', '8GB') + "'; SET threads=" + os.environ.get('FIH_THREADS', '8') + "")
c.execute(f"SET temp_directory='{ROOT}/analysis/tmp'" if not KAGGLE else "SET temp_directory='/tmp/duckdb_tmp'")
t0 = time.time()

# ---------- labels per snapshot ----------
c.execute(f"""create table mule as select account_id, min(flag_date)::date fd, arg_min(source, flag_date) src
  from read_parquet('{D1}/labels_train/mule_flags_*.parquet') group by 1""")
c.execute(f"""create table acc as select account_id, customer_id, bank_id, open_date::date open_date, close_date::date close_date,
  branch_id from {ACC_SRC}""")
snap_sql = " union all ".join(f"select '{k}' snap, date '{v}' T, '{ROLE[k]}' \"role\"" for k, v in SNAP.items())
c.execute(f"""create table ent as
  select s.snap, s.T, s."role", a.account_id, a.customer_id, a.bank_id,
    case when s."role"='test' then null else coalesce((m.fd > s.T - interval 90 day and m.fd <= s.T + interval 120 day)::int, 0) end y,
    m.fd flag_date
  from ({snap_sql}) s cross join acc a left join mule m using(account_id)
  where a.open_date <= s.T and (a.close_date is null or a.close_date > s.T) and (m.fd is null or m.fd > s.T - interval 90 day)""")
lab = c.execute("select snap, bank_id, count(*) n, sum(y) pos from ent group by all order by 1,2").df()
print(lab.to_string()); print("labels", round(time.time() - t0), "s")

# ---------- grouping: customer vs ring ----------
cus = c.execute(f"select customer_id, bank_id, pan_hash, aadhaar_hash, mobile_hash from '{D1}/customers/customers.parquet'").df()
dev = c.execute(f"select distinct customer_id, device_id from read_parquet('{D3}/devices/bindings/*.parquet')").df()
ids = sorted(set(cus.customer_id) | set(dev.customer_id)); idx = {k: i for i, k in enumerate(ids)}
par = np.arange(len(ids))
def root(i):
    while par[i] != i:
        par[i] = par[par[i]]; i = par[i]
    return i
def link(groups):
    for g in groups:
        if len(g) < 2 or len(g) > 50:       # cap: very common tokens are not ring evidence
            continue
        r0 = root(idx[g[0]])
        for o in g[1:]:
            r = root(idx[o])
            if r != r0: par[r] = r0
for col in ["pan_hash", "aadhaar_hash", "mobile_hash"]:
    link(cus.dropna(subset=[col]).groupby(col).customer_id.apply(list).tolist())
link(dev.groupby("device_id").customer_id.apply(list).tolist())
ring = pd.Series([root(i) for i in range(len(ids))], index=ids, name="ring")
sizes = ring.value_counts()
print("ring components:", len(sizes), "largest:", sizes.head(5).tolist(), "singletons:", (sizes == 1).sum())
ent = c.execute("select * from ent").df()
ent["ring_id"] = "R" + ent.customer_id.map(ring).fillna(-1).astype(int).astype(str)
ent["cust_group"] = ent.customer_id

def assign_folds(df, gcol):
    """Per group: one fold for all training snapshots; stratified by bank x (any positive)."""
    tr = df[df.role == "train"]
    g = tr.groupby(gcol).agg(bank=("bank_id", "first"), pos=("y", "max")).reset_index()
    rng = np.random.RandomState(SEED)
    g["fold"] = -1
    for (b, p), part in g.groupby(["bank", "pos"]):
        perm = rng.permutation(len(part))
        g.loc[part.index[perm], "fold"] = np.arange(len(part)) % K
    return dict(zip(g[gcol], g.fold))
for gcol in ["cust_group", "ring_id"]:
    m = assign_folds(ent, gcol)
    ent[f"fold_{gcol}"] = np.where(ent.role == "train", ent[gcol].map(m), -1)
rings_multi_bank = ent[ent.role == "train"].groupby("ring_id").bank_id.nunique()
rmb = rings_multi_bank[rings_multi_bank > 1].index
pos_rmb = ent[(ent.role == "train") & ent.ring_id.isin(rmb)].y.sum() / ent[ent.role == "train"].y.sum()
print(f"rings spanning 2+ banks: {len(rmb)}; share of training positives in them: {pos_rmb:.1%}")
ent.to_parquet(f"{OUT}/_ent_candidates.parquet", index=False)
json.dump({"labels": lab.to_dict("records"), "n_rings": int(len(sizes)), "largest_ring": int(sizes.iloc[0]),
           "rings_multi_bank": int(len(rmb)), "pos_share_multi_bank_rings": float(pos_rmb),
           "runtime_s": round(time.time() - t0)}, open(f"{OUT}/_split_stats.json", "w"), indent=1, default=str)
print("done", round(time.time() - t0), "s")
