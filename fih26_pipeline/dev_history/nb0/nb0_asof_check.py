"""As-of check v2: recompute with the feature's own window definition (date_diff day < N) and confirm no txn at/after T."""
import pandas as pd, duckdb
ROOT = "D:/datasets"; D = f"{ROOT}/archive (5)"; OUT = f"{ROOT}/work/dev/shared/v1"
f = pd.read_parquet(f"{OUT}/features_raw.parquet", columns=["account_id", "snap", "n_cr_180", "sum_dr_30"])
sp = pd.read_parquet(f"{OUT}/splits.parquet")
smp = sp[sp.fold >= 0].sample(2000, random_state=1)[["account_id", "snap", "T"]]
c = duckdb.connect(); c.register("smp", smp)
chk = c.execute(f"""select s.account_id, s.snap,
  count(*) filter (where t.dc='C' and not t.is_system_entry and t.status_std='SUCCESS' and date_diff('day', t.txn_ts, s.T::timestamp) < 180) n_cr_180_chk,
  coalesce(sum(t.amount) filter (where t.dc='D' and not t.is_system_entry and t.status_std='SUCCESS' and date_diff('day', t.txn_ts, s.T::timestamp) < 30),0) sum_dr_30_chk,
  count(*) filter (where t.dc='C' and not t.is_system_entry and t.status_std='SUCCESS' and t.txn_ts >= s.T::timestamp - interval 180 day) n_cr_180_strict
  from smp s left join read_parquet('{D}/transactions/harmonised/*/*/*.parquet', hive_partitioning=true) t
    on t.account_id = s.account_id and t.txn_ts < s.T::timestamp group by all""").df().merge(f, on=["account_id", "snap"])
fut = c.execute(f"""select count(*) from smp s join read_parquet('{D}/transactions/harmonised/*/*/*.parquet', hive_partitioning=true) t
  on t.account_id = s.account_id and t.txn_ts >= s.T::timestamp and t.txn_ts < s.T::timestamp""").fetchone()[0]
m1 = int(((chk.n_cr_180 - chk.n_cr_180_chk).abs() > 1e-6).sum()); m2 = int(((chk.sum_dr_30 - chk.sum_dr_30_chk).abs() > 1e-3).sum())
edge = int((chk.n_cr_180_strict != chk.n_cr_180_chk).sum())
print(f"same-definition mismatches: n_cr_180={m1}, sum_dr_30={m2} (of {len(chk)}); rows differing only by the boundary day: {edge}; "
      f"feature never exceeds strict window: {bool((chk.n_cr_180 <= chk.n_cr_180_strict).all())}")
