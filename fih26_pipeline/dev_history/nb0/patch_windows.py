p = "D:/datasets/analysis/nb0/nb0_features.py"
s = open(p, encoding="utf-8").read()
W = " and {c} >= e.T - interval 180 day"
rep = [
    ("         where b.bind_ts < e.T group by all)", "         where b.bind_ts < e.T and b.bind_ts >= e.T - interval 180 day group by all)"),
    ("from ent e join b on b.account_id = e.account_id and b.bind_ts < e.T left join dc",
     "from ent e join b on b.account_id = e.account_id and b.bind_ts < e.T and b.bind_ts >= e.T - interval 180 day left join dc"),
    ("on m.customer_id = e.customer_id where m.change_ts < e.T group by all",
     "on m.customer_id = e.customer_id where m.change_ts < e.T and m.change_ts >= e.T - interval 180 day group by all"),
    ("a on a.account_id = e.account_id and a.alert_date < e.T group by all",
     "a on a.account_id = e.account_id and a.alert_date < e.T and a.alert_date >= e.T - interval 180 day group by all"),
    ("l on l.account_id = e.account_id and l.marked_ts < e.T group by all",
     "l on l.account_id = e.account_id and l.marked_ts < e.T and l.marked_ts >= e.T - interval 180 day group by all"),
    ("k on k.account_id = e.account_id and k.complaint_ts < e.T group by all",
     "k on k.account_id = e.account_id and k.complaint_ts < e.T and k.complaint_ts >= e.T - interval 180 day group by all"),
    ("acct_dev as (select e.snap, e.account_id, count(distinct dm.device_id) n from ent e join b on b.account_id = e.account_id and b.bind_ts < e.T",
     "acct_dev as (select e.snap, e.account_id, count(distinct dm.device_id) n from ent e join b on b.account_id = e.account_id and b.bind_ts < e.T and b.bind_ts >= e.T - interval 180 day"),
    ("try_cast(r.paid_date as date) < e.T and r.bounce_flag",
     "try_cast(r.paid_date as date) < e.T and try_cast(r.paid_date as date) >= e.T - interval 180 day and r.bounce_flag"),
]
for a, b in rep:
    assert a in s, a[:80]; s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s); print("patched", len(rep))
