p = "D:/datasets/analysis/nb0/nb0_features.py"
s = open(p, encoding="utf-8").read()
rep = [
    (" min(ago) days_since_last_txn, max(ago) days_since_first_txn_in_window,", " min(ago) days_since_last_txn,"),
    ("coalesce(br.n_mule,0) branch_prior_mules, coalesce(br.n_mule,0)::double", "coalesce(br.n_mule,0)::double"),
    # payee views: rolling 6-month window instead of cumulative (removes snapshot-time drift)
    ("pp as (select m.snap, n.payee_ref, count(distinct n.account_id) n_payers from mon m join net n on n.month < m.mlim group by all)",
     "pp as (select m.snap, n.payee_ref, count(distinct n.account_id) n_payers from mon m join net n on n.month < m.mlim and n.month >= m.mlim - 6 group by all)"),
    ("from ent e join mon m on m.snap = e.snap join net n on n.account_id = e.account_id and n.month < m.mlim\n  join pp on",
     "from ent e join mon m on m.snap = e.snap join net n on n.account_id = e.account_id and n.month < m.mlim and n.month >= m.mlim - 6\n  join pp on"),
    ("nb as (select m.snap, p.payee_identifier, count(distinct r.bank_id) nb from mon m join '{D3}/payees/payee_registry.parquet' r on r.first_seen_ts < m.T",
     "nb as (select m.snap, p.payee_identifier, count(distinct r.bank_id) nb from mon m join '{D3}/payees/payee_registry.parquet' r on r.first_seen_ts < m.T and r.first_seen_ts >= m.T - interval 6 month"),
    ("from ent e join mon m on m.snap = e.snap join net n on n.account_id = e.account_id and n.month < m.mlim\n  join pr on",
     "from ent e join mon m on m.snap = e.snap join net n on n.account_id = e.account_id and n.month < m.mlim and n.month >= m.mlim - 6\n  join pr on"),
]
for a, b in rep:
    assert a in s, a[:70]
    s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s); print("patched")
