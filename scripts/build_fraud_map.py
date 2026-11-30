"""Pre-compute the Fraud Map data from NFPC transaction GPS (transactions_additional).

One pin per account (median of its geotagged transactions) for:
  - every confirmed mule (train_labels.is_mule = 1)
  - accounts the model flags (score in the top 2% of scored accounts)
  - a random sample of legitimate accounts, for contrast
plus a 0.5-degree density grid of mule vs legitimate geotagged transactions.

    python scripts/build_fraud_map.py      # -> work/fraud_map.json (stays local, like all NFPC data)
"""
import json
import sys
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fedshield.config import WORK  # noqa: E402

N = ROOT / "nfpc"
OUT = WORK / "fraud_map.json"
LEGIT_SAMPLE = 4000
GRID = 0.5

t0 = time.time()
lab = pd.read_parquet(N / "train_labels.parquet")
acc = pd.read_parquet(N / "accounts.parquet", columns=["account_id", "branch_code", "account_opening_date", "avg_balance"])
br = pd.read_parquet(N / "branch.parquet", columns=["branch_code", "branch_city", "branch_type"])
sc = pd.read_parquet(WORK / "models" / "nfpc_full_scores.parquet", columns=["account_id", "score", "split"])

mules = set(lab.loc[lab.is_mule == 1, "account_id"])
thr = float(sc.score.quantile(0.98))
flagged = set(sc.loc[sc.score >= thr, "account_id"])
rng = np.random.default_rng(7)
legit_pool = lab.loc[lab.is_mule == 0, "account_id"].to_numpy()
legit = set(rng.choice(legit_pool, LEGIT_SAMPLE, replace=False))
keep = pd.DataFrame({"account_id": sorted(mules | flagged | legit)})
print(f"accounts: {len(mules)} mules, {len(flagged)} flagged, {len(legit)} legit sample -> {len(keep)}", flush=True)

con = duckdb.connect()
con.execute("SET threads TO 8")
con.register("keep", keep)
tx = (N / "transactions" / "*" / "*.parquet").as_posix()
ad = (N / "transactions_additional" / "*" / "*.parquet").as_posix()
con.execute(f"""
CREATE TABLE t AS
SELECT t.transaction_id, t.account_id, t.transaction_timestamp AS ts, t.channel, t.amount
FROM read_parquet('{tx}') t JOIN keep k USING (account_id)""")
print(f"txns for kept accounts: {con.execute('select count(*) from t').fetchone()[0]:,}  ({time.time()-t0:.0f}s)", flush=True)
con.execute(f"""
CREATE TABLE g AS
SELECT t.*, a.latitude AS lat, a.longitude AS lon
FROM t JOIN read_parquet('{ad}') a USING (transaction_id)
WHERE a.latitude IS NOT NULL AND a.latitude BETWEEN 6 AND 37 AND a.longitude BETWEEN 68 AND 98""")
print(f"geotagged: {con.execute('select count(*) from g').fetchone()[0]:,}  ({time.time()-t0:.0f}s)", flush=True)

per = con.execute("""
SELECT account_id, median(lat) lat, median(lon) lon, count(*) n_geo,
       sum(amount) amt, min(ts) first_ts, max(ts) last_ts,
       stddev_samp(lat) + stddev_samp(lon) spread
FROM g GROUP BY account_id""").df()
chan = con.execute("SELECT account_id, channel, count(*) n FROM g GROUP BY ALL").df()
top_ch = chan.sort_values("n", ascending=False).drop_duplicates("account_id").set_index("account_id").channel

per = (per.merge(acc, on="account_id", how="left").merge(br, on="branch_code", how="left")
          .merge(lab[["account_id", "is_mule", "mule_flag_date", "alert_reason"]], on="account_id", how="left")
          .merge(sc[["account_id", "score"]], on="account_id", how="left"))
per["top_channel"] = per.account_id.map(top_ch)
per["kind"] = np.where(per.account_id.isin(mules), "mule", np.where(per.account_id.isin(flagged), "flagged", "legit"))

def iso(v):
    return None if pd.isna(v) else str(pd.Timestamp(v).date())

pins = [{
    "id": r.account_id, "kind": r.kind, "lat": round(float(r.lat), 4), "lon": round(float(r.lon), 4),
    "city": r.branch_city, "btype": r.branch_type, "n": int(r.n_geo), "amt": round(float(r.amt or 0), 2),
    "ch": r.top_channel, "score": None if pd.isna(r.score) else round(float(r.score), 4),
    "flag": iso(r.mule_flag_date), "reason": None if pd.isna(r.alert_reason) else str(r.alert_reason),
    "first": iso(r.first_ts), "last": iso(r.last_ts),
    "spread": None if pd.isna(r.spread) else round(float(r.spread), 3),
} for r in per.itertuples()]

# density grid: geotagged transactions of mules vs legit sample
mule_df = pd.DataFrame({"account_id": sorted(mules)})
con.register("mule_df", mule_df)
grid = con.execute(f"""
SELECT round(floor(lat/{GRID})*{GRID}, 2) glat, round(floor(lon/{GRID})*{GRID}, 2) glon,
       count(*) FILTER (WHERE account_id IN (SELECT account_id FROM mule_df)) mule,
       count(*) FILTER (WHERE account_id NOT IN (SELECT account_id FROM mule_df)) other
FROM g GROUP BY ALL""").df()

by_city = (per.groupby("branch_city").agg(accounts=("account_id", "size"),
           mules=("kind", lambda k: int((k == "mule").sum())), flagged=("kind", lambda k: int((k == "flagged").sum())),
           lat=("lat", "median"), lon=("lon", "median")).reset_index().rename(columns={"branch_city": "city"}))
# true mule rate per branch city over ALL labelled accounts (not just the map sample)
full = lab.merge(acc[["account_id", "branch_code"]], on="account_id").merge(br, on="branch_code")
rate = full.groupby("branch_city").is_mule.agg(["mean", "sum", "size"]).reset_index()
by_city = by_city.merge(rate.rename(columns={"branch_city": "city", "mean": "rate", "sum": "mules_all", "size": "labelled"}), on="city", how="left")

mule_ch = con.execute("""SELECT channel, count(*) n, sum(amount) amt FROM g
                         WHERE account_id IN (SELECT account_id FROM mule_df) GROUP BY 1 ORDER BY 2 DESC""").df()
months = (lab.loc[lab.is_mule == 1, "mule_flag_date"].dropna().pipe(pd.to_datetime)
             .dt.to_period("M").astype(str).value_counts().sort_index())
cov = con.execute(f"""SELECT count(*) total, count(a.latitude) geo
                      FROM read_parquet('{ad}') a USING SAMPLE 2%""").fetchone()

out = {
    "generated": pd.Timestamp.now().isoformat(timespec="seconds"),
    "source": "NFPC Phase-2: transactions_additional latitude/longitude joined to transactions and train_labels",
    "flag_threshold": round(thr, 4),
    "geo_coverage": round(cov[1] / cov[0], 4),
    "counts": per.kind.value_counts().to_dict(),
    "pins": pins,
    "grid": {"size": GRID, "cells": grid.round(2).to_dict("records")},
    "cities": json.loads(by_city.round(5).to_json(orient="records")),
    "channels": json.loads(mule_ch.round(2).to_json(orient="records")),
    "months": [{"m": k, "n": int(v)} for k, v in months.items()],
}
OUT.write_text(json.dumps(out, default=str))
print(f"wrote {OUT} ({OUT.stat().st_size/1e6:.1f} MB) in {time.time()-t0:.0f}s: {out['counts']}")
