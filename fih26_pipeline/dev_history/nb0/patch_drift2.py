p = "D:/datasets/analysis/nb0/nb0_features.py"
s = open(p, encoding="utf-8").read()
rep = [
    ("  count(*) filter (where sys) n_system_180,\n", ""),
    # flag history: trailing 6-month window of prior flags (same length at every snapshot)
    ("mk as (select s.snap, s.T, m.account_id from snaps s join mule m on m.fd < s.T),",
     "mk as (select s.snap, s.T, m.account_id from snaps s join mule m on m.fd < s.T and m.fd >= s.T - interval 6 month),"),
]
for a, b in rep:
    assert a in s, a[:70]; s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)
c = "D:/datasets/analysis/nb0/nb0_contract.py"
s = open(c, encoding="utf-8").read()
a = '    adv = {"auc": adv_auc, "top_drift": imp.round(1).to_dict()}'
b = '''    clock = [x for x in cols if x in ("acct_age_days", "tenure_days", "days_since_kyc_update", "cust_age_years", "days_since_last_binding",
             "days_since_mobile_change", "days_since_alert", "days_since_lien")]
    c2 = [x for x in cols if x not in clock]
    m2 = lgb.LGBMClassifier(n_estimators=200, learning_rate=0.05, num_leaves=31, verbose=-1).fit(Xs[c2][idx], yy[idx])
    adv_nc = float(roc_auc_score(yy[~idx], m2.predict_proba(Xs[c2][~idx])[:, 1]))
    imp2 = pd.Series(m2.booster_.feature_importance("gain"), index=c2).sort_values(ascending=False).head(10)
    adv = {"auc": adv_auc, "top_drift": imp.round(1).to_dict(), "auc_without_clock_features": adv_nc,
           "top_drift_without_clock": imp2.round(1).to_dict(), "clock_features": clock}'''
assert a in s; s = s.replace(a, b)
open(c, "w", encoding="utf-8").write(s); print("patched")
