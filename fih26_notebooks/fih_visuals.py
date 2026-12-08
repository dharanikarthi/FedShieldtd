"""EDA and model visuals for the FIH26 notebooks.

Every chart is drawn from real files: cached aggregates in _eda_cache/ (made by eda_compute.py) and saved
predictions and metrics. Outputs hold only aggregates and curves: no raw rows, account ids or names.
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve, roc_curve, average_precision_score, roc_auc_score

R = Path("D:/datasets")
C = R / "notebooks_fih26/_eda_cache"
S = R / "work/full/shared/v1"
NB1 = R / "work/full/nb1"
NB23 = R / "work/full/nb23"
FS = Path("D:/FedShield/work/fih26")
BID = {"BNK_1HVW7FN4W8": "Sahyadri", "BNK_39NSYXAQ6V": "Meridian", "BNK_3KC40AK69X": "Unnati", "BNK_0D317PCJEW": "Deccan", "BNK_1DKTCR5W5B": "Swift"}
KEY = {"A_Sahyadri": "Sahyadri", "B_Meridian": "Meridian", "C_Unnati": "Unnati", "D_Deccan": "Deccan", "E_Swift": "Swift"}
ORDER = ["Sahyadri", "Meridian", "Unnati", "Deccan", "Swift"]
BC = dict(zip(ORDER, ["#3987e5", "#d95926", "#199e70", "#9b59d0", "#c2a000"]))  # validated categorical order (dataviz validator: PASS)
MC = {"L": "#8a94a6", "F": "#3987e5", "FP": "#199e70", "R1": "#d95926", "R2": "#9b59d0", "LR": "#c2a000"}
MUTED, INK = "#6b7280", "#1f2937"
SNAP = ["T1", "T2", "T3", "T4"]

plt.rcParams.update({"font.size": 9, "axes.titlesize": 10.5, "axes.titleweight": "bold", "axes.titlelocation": "left",
                     "axes.edgecolor": "#c9ced6", "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.grid": True, "grid.color": "#eceff3", "grid.linewidth": .8, "axes.axisbelow": True,
                     "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False, "lines.linewidth": 2})


def P(name):
    return pd.read_parquet(C / f"{name}.parquet")


def meta():
    return json.load(open(C / "_meta.json"))


def _lab(ax, x, y, s, **k):
    ax.annotate(s, (x, y), fontsize=7.5, color=INK, ha="center", va="bottom", **k)


# ------------------------------------------------------------------ EDA (shared by all notebooks)
def eda_coverage():
    cv = P("coverage")
    cv["bank"] = cv.bank_id.map(BID)
    fig, ax = plt.subplots(1, 2, figsize=(13, 3.8))
    w = .16
    for i, b in enumerate(ORDER):
        g = cv[cv.bank == b].set_index("snap").reindex(SNAP)
        x = np.arange(4) + (i - 2) * w
        ax[0].bar(x, g.n / 1e3, w * .9, color=BC[b], label=b)
        r = g.base_rate * 100
        ax[1].plot(range(3), r.iloc[:3], marker="o", ms=7, color=BC[b], label=b, mec="white", mew=1.5)
        ax[1].annotate(f"{b} {r.iloc[2]:.2f}%", (2.05, r.iloc[2]), fontsize=7.5, color=INK, va="center")
    ax[0].set_xticks(range(4), ["T1 train", "T2 train", "T3 holdout", "T4 test"])
    ax[0].set_ylabel("accounts (thousands)")
    ax[0].set_title("Accounts per bank and snapshot")
    ax[0].legend(ncol=5, fontsize=8, loc="upper left", bbox_to_anchor=(0, -.1))
    ax[1].set_xticks(range(3), ["T1", "T2", "T3"])
    ax[1].set_xlim(-.2, 2.9)
    ax[1].set_ylabel("base rate: mule within 6 months (%)")
    ax[1].set_title("Label base rate by bank (T4 is unlabelled)")
    t = cv.pivot_table(index="bank", columns="snap", values=["n", "pos", "base_rate"]).reindex(ORDER)
    tab = pd.DataFrame({f"{s} accounts": t[("n", s)].map("{:,.0f}".format) for s in SNAP})
    for s in SNAP[:3]:
        tab[f"{s} mules"] = t[("pos", s)].map("{:,.0f}".format)
        tab[f"{s} rate"] = (t[("base_rate", s)] * 100).map("{:.3f}%".format)
    tot = cv.groupby("snap").agg(n=("n", "sum"), pos=("pos", "sum"))
    return fig, tab, tot


def eda_flags():
    f = P("flags_month")
    f["bank"] = f.bank_id.map(BID)
    p = f.groupby(["m", "bank"]).n.sum().unstack().reindex(columns=ORDER).fillna(0)
    fig, ax = plt.subplots(figsize=(13, 3.6))
    bot = np.zeros(len(p))
    for b in ORDER:
        ax.bar(p.index, p[b], width=25, bottom=bot, color=BC[b], label=b, edgecolor="white", linewidth=.6)
        bot += p[b].values
    for s, d in {"T1": "2024-09-30", "T2": "2024-12-31", "T3": "2025-06-30", "T4": "2025-12-31"}.items():
        ax.axvline(pd.Timestamp(d), color=INK, lw=1, ls="--")
        ax.text(pd.Timestamp(d), bot.max() * 1.02, s, fontsize=8, ha="center", color=INK)
    ax.set_title("When are accounts first flagged as mules? Flags per month, stacked by bank")
    ax.set_ylabel("mule flags")
    ax.legend(ncol=5, fontsize=8, loc="upper left")
    src = f.groupby("source").n.sum().sort_values(ascending=False).to_frame("flags")
    return fig, src, int(f.n.sum())


def eda_txn():
    t = P("txn_month_channel")
    top = t.groupby("channel_std").n.sum().sort_values(ascending=False).index[:6].tolist()
    t["ch"] = np.where(t.channel_std.isin(top), t.channel_std, "Other channels")
    t["bank"] = t.bank_id.map(BID)
    fig, ax = plt.subplots(1, 2, figsize=(13, 3.8))
    pm = t.groupby(["month", "bank"]).n.sum().unstack().reindex(columns=ORDER) / 1e6
    for b in ORDER:
        ax[0].plot(pd.to_datetime(pm.index), pm[b], color=BC[b], label=b, marker="o", ms=3)
        ax[0].annotate(b, (pd.to_datetime(pm.index[-1]), pm[b].iloc[-1]), fontsize=7.5, color=INK, xytext=(4, 0), textcoords="offset points", va="center")
    ax[0].set_title("Transactions per month, by bank")
    ax[0].set_ylabel("transactions (millions)")
    chs = top + ["Other channels"]
    seq = ["#1d4f91", "#3987e5", "#6aa6ee", "#9cc4f4", "#c6dcf8", "#e2edfb", "#d5d9e0"]
    pc = t.groupby(["month", "ch"]).n.sum().unstack().reindex(columns=chs).fillna(0)
    share = pc.div(pc.sum(1), axis=0) * 100
    bot = np.zeros(len(share))
    for i, c in enumerate(chs):
        ax[1].bar(pd.to_datetime(share.index), share[c], width=25, bottom=bot, color=seq[i], label=c, edgecolor="white", linewidth=.6)
        bot += share[c].values
    ax[1].set_title("Channel mix per month (share of transactions)")
    ax[1].set_ylabel("% of transactions")
    ax[1].set_ylim(0, 100)
    ax[1].legend(fontsize=7.5, ncol=4, loc="upper left", bbox_to_anchor=(0, -.12))
    tab = t.groupby("ch").agg(transactions=("n", "sum"), amount=("amt", "sum")).reindex(chs)
    tab["share"] = (tab.transactions / tab.transactions.sum() * 100).round(1).astype(str) + "%"
    tab["avg amount (₹)"] = (tab.amount / tab.transactions).round(0)
    tab["transactions"] = tab.transactions.map("{:,.0f}".format)
    tab["amount"] = (tab.amount / 1e9).round(1).astype(str) + " bn"
    return fig, tab, int(t.n.sum()), t.month.min(), t.month.max()


def eda_amounts():
    a = P("amount_hist")
    fig, ax = plt.subplots(1, 2, figsize=(13, 3.6), sharey=True)
    stats = []
    for i, dc in enumerate(["C", "D"]):
        for m, col, lab in [(False, "#8a94a6", "Other accounts"), (True, "#d95926", "Mule accounts (ever flagged)")]:
            g = a[(a.dc == dc) & (a.is_mule == m)].groupby("bin").n.sum().sort_index()
            g = g[(g.index >= 0) & (g.index <= 7)]
            ax[i].plot(10 ** g.index, g / g.sum() * 100, color=col, label=lab)
            ax[i].fill_between(10 ** g.index, g / g.sum() * 100, color=col, alpha=.08)
            cdf = g.cumsum() / g.sum()
            stats.append({"direction": "credit" if dc == "C" else "debit", "group": lab, "sampled txns": int(g.sum()),
                          "median ≈ ₹": round(float(10 ** cdf[cdf >= .5].index[0])), "share ≥ ₹10k": f"{(1 - cdf[cdf.index < 4].iloc[-1]) * 100:.1f}%"})
        ax[i].set_xscale("log")
        ax[i].set_xlabel("amount (₹, log scale)")
        ax[i].set_title(f"{'Credit' if dc == 'C' else 'Debit'} amounts: mules vs others")
    ax[0].set_ylabel("% of transactions in bin")
    ax[0].legend(fontsize=8)
    return fig, pd.DataFrame(stats).set_index(["direction", "group"])


def eda_missing():
    m = P("missing_family_bank").reindex(columns=ORDER)
    m = m.loc[m.max(1).sort_values(ascending=False).index]
    fig, ax = plt.subplots(figsize=(8.5, 5))
    im = ax.imshow(m.values * 100, cmap="Blues", vmin=0, vmax=100, aspect="auto")
    ax.set_xticks(range(5), ORDER)
    ax.set_yticks(range(len(m)), m.index)
    ax.grid(False)
    for i in range(m.shape[0]):
        for j in range(m.shape[1]):
            v = m.values[i, j] * 100
            ax.text(j, i, f"{v:.0f}%", ha="center", va="center", fontsize=7.5, color="white" if v > 55 else INK)
    ax.set_title("Missing values by feature family and bank (mean share of missing cells)")
    fig.colorbar(im, ax=ax, shrink=.7, label="% missing")
    return fig, m


def eda_top():
    h, sep, mt = P("top_hist"), P("top_sep"), meta()
    top = mt["top"][:8]
    fig, axes = plt.subplots(2, 4, figsize=(14, 5.6))
    for ax, f in zip(axes.flat, top):
        for y, col, lab in [(0, "#8a94a6", "others"), (1, "#d95926", "mules")]:
            g = h[(h.feature == f) & (h.y == y)]
            if g.n.sum() == 0:
                continue
            mid = (g.lo + g.hi) / 2
            ax.plot(mid, g.n / g.n.sum() * 100, color=col, label=lab, drawstyle="steps-mid")
        s = sep.set_index("feature").loc[f]
        ax.set_title(f"{f}\nsingle-feature AUC {s.auc_single:.2f} · missing {s.missing * 100:.0f}%", fontsize=8.5)
        ax.set_xlabel("sign·log1p(value)", fontsize=7.5)
    axes.flat[0].legend(fontsize=8)
    fig.suptitle("Top 8 features of the pooled model R1: distribution, mules vs others", x=.01, ha="left", fontweight="bold")
    fig.tight_layout()
    t = sep.set_index("feature")[["auc_single", "median_mule", "median_other", "mean_mule", "mean_other", "missing"]].round(3)
    t.columns = ["single-feature AUC", "median (mules)", "median (others)", "mean (mules)", "mean (others)", "missing share"]
    return fig, t


def eda_drift():
    d = P("drift").sort_values("psi_T1_T3")
    fig, ax = plt.subplots(figsize=(8.5, 4))
    cols = ["#d95926" if v >= .2 else "#c2a000" if v >= .1 else "#8a94a6" for v in d.psi_T1_T3]
    ax.barh(d.feature, d.psi_T1_T3, color=cols, height=.6)
    for i, v in enumerate(d.psi_T1_T3):
        ax.text(v + .003, i, f"{v:.3f}", va="center", fontsize=7.5, color=INK)
    ax.axvline(.1, color=MUTED, lw=1, ls=":")
    ax.axvline(.2, color=MUTED, lw=1, ls="--")
    ax.text(.1, len(d) - .4, " 0.1 watch", fontsize=7.5, color=MUTED)
    ax.text(.2, len(d) - .4, " 0.2 shift", fontsize=7.5, color=MUTED)
    ax.set_title("Drift T1 → T3 for the top features (PSI on T1 deciles)")
    ax.set_xlabel("population stability index")
    return fig, d.set_index("feature").round(3)


def eda_corr():
    c = P("top_corr")
    fig, ax = plt.subplots(figsize=(8, 6.4))
    im = ax.imshow(c.values, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(c)), c.columns, rotation=60, ha="right", fontsize=7.5)
    ax.set_yticks(range(len(c)), c.index, fontsize=7.5)
    ax.grid(False)
    for i in range(len(c)):
        for j in range(len(c)):
            v = c.values[i, j]
            if i != j and abs(v) >= .3:
                ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=6.5, color="white" if abs(v) > .6 else INK)
    ax.set_title("Spearman correlation of the top 12 features (|ρ| ≥ 0.3 labelled)")
    fig.colorbar(im, ax=ax, shrink=.75)
    return fig


# ------------------------------------------------------------------ model visuals
def _curves(df, title, groups, color_of, kind="pr"):
    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    for g, sub in groups(df):
        if sub.y.nunique() < 2:
            continue
        if kind == "pr":
            p, r, _ = precision_recall_curve(sub.y, sub.p)
            ax.plot(r, p, color=color_of(g), label=f"{g}  AP {average_precision_score(sub.y, sub.p):.3f}", lw=1.8)
        else:
            f, t, _ = roc_curve(sub.y, sub.p)
            ax.plot(f, t, color=color_of(g), label=f"{g}  AUC {roc_auc_score(sub.y, sub.p):.3f}", lw=1.8)
    if kind == "roc":
        ax.plot([0, 1], [0, 1], color="#c9ced6", lw=1, ls="--")
        ax.set_xlabel("false positive rate")
        ax.set_ylabel("true positive rate")
    else:
        ax.set_xlabel("recall")
        ax.set_ylabel("precision")
        ax.set_ylim(0, 1)
    ax.set_title(title)
    ax.legend(fontsize=7.5)
    return fig


def by_bank(df):
    for b in ORDER:
        yield b, df[df.bank.map(BID) == b]


def pooled_curves():
    r1 = pd.read_parquet(NB1 / "predictions_R1.parquet")
    r1 = r1[r1.split == "holdout"]
    r2 = pd.read_parquet(NB1 / "predictions_R2_LR.parquet")
    r2 = r2[r2.split == "holdout"] if "split" in r2 else r2
    allm = pd.concat([r1, r2])
    figs = []
    for kind in ("pr", "roc"):
        fig, ax = plt.subplots(1, 2, figsize=(13, 4.4))
        for m, g in allm.groupby("model"):
            if kind == "pr":
                p, r, _ = precision_recall_curve(g.y, g.p)
                ax[0].plot(r, p, color=MC.get(m, MUTED), label=f"{m}  AP {average_precision_score(g.y, g.p):.3f}")
            else:
                f, t, _ = roc_curve(g.y, g.p)
                ax[0].plot(f, t, color=MC.get(m, MUTED), label=f"{m}  AUC {roc_auc_score(g.y, g.p):.3f}")
        for b, g in by_bank(r1):
            if kind == "pr":
                p, r, _ = precision_recall_curve(g.y, g.p)
                ax[1].plot(r, p, color=BC[b], label=f"{b}  AP {average_precision_score(g.y, g.p):.3f}", lw=1.6)
            else:
                f, t, _ = roc_curve(g.y, g.p)
                ax[1].plot(f, t, color=BC[b], label=f"{b}  AUC {roc_auc_score(g.y, g.p):.3f}", lw=1.6)
        for a in ax:
            a.legend(fontsize=7.5)
            if kind == "roc":
                a.plot([0, 1], [0, 1], color="#c9ced6", lw=1, ls="--")
                a.set_xlabel("false positive rate"); a.set_ylabel("true positive rate")
            else:
                a.set_xlabel("recall"); a.set_ylabel("precision"); a.set_ylim(0, 1)
        nm = "Precision–recall" if kind == "pr" else "ROC"
        ax[0].set_title(f"{nm}, holdout T3, all banks: R1 vs R2 vs LR")
        ax[1].set_title(f"{nm}, holdout T3, pooled R1 per bank")
        figs.append(fig)
    return figs, allm


def calibration(allm):
    fig, ax = plt.subplots(1, 2, figsize=(13, 4))
    rows = []
    for m, g in allm.groupby("model"):
        q = pd.qcut(g.p.rank(method="first"), 20, labels=False)
        c = g.groupby(q).agg(p=("p", "mean"), y=("y", "mean"), n=("y", "size"))
        ax[0].plot(c.p, c.y, marker="o", ms=5, color=MC.get(m, MUTED), label=m, mec="white")
        top = g.nlargest(int(len(g) * .05), "p")
        rows.append({"model": m, "holdout rows": len(g), "mean score": round(g.p.mean(), 4), "observed rate": round(g.y.mean(), 4),
                     "top-5% observed rate": round(top.y.mean(), 4), "lift in top 5%": round(top.y.mean() / g.y.mean(), 1)})
    lim = max(ax[0].get_xlim()[1], ax[0].get_ylim()[1])
    ax[0].plot([0, lim], [0, lim], color="#c9ced6", ls="--", lw=1)
    ax[0].set_xscale("symlog", linthresh=1e-3); ax[0].set_yscale("symlog", linthresh=1e-3)
    ax[0].set_xlabel("mean predicted score (20 quantile bins)"); ax[0].set_ylabel("observed mule rate")
    ax[0].set_title("Calibration on the holdout (1:10 weighted training)")
    ax[0].legend(fontsize=8)
    for m, g in allm.groupby("model"):
        s = g.sort_values("p", ascending=False)
        cum = s.y.cumsum() / s.y.sum()
        x = np.arange(1, len(s) + 1) / len(s) * 100
        ax[1].plot(x, cum * 100, color=MC.get(m, MUTED), label=m)
    ax[1].plot([0, 100], [0, 100], color="#c9ced6", ls="--", lw=1)
    ax[1].set_xlim(0, 20)
    ax[1].axvline(5, color=MUTED, ls=":", lw=1)
    ax[1].set_xlabel("% of holdout accounts reviewed (highest score first)"); ax[1].set_ylabel("% of mules caught")
    ax[1].set_title("Gain curve: mules caught vs review effort")
    ax[1].legend(fontsize=8)
    return fig, pd.DataFrame(rows).set_index("model")


def importance(n=20):
    imp = pd.read_csv(NB1 / "feature_importance_R1.csv", index_col=0).iloc[:, 0].sort_values(ascending=False)
    fd = pd.read_csv(S / "feature_dict.csv").set_index("name")
    top = imp.head(n)[::-1]
    fams = fd.family.reindex(top.index).fillna("other")
    fam_order = list(dict.fromkeys(fd.family.reindex(imp.head(n).index).fillna("other")))
    pal = ["#3987e5", "#d95926", "#199e70", "#9b59d0", "#c2a000", "#8a94a6", "#1d4f91", "#b0413e"]
    fc = {f: pal[i % len(pal)] for i, f in enumerate(fam_order)}
    fig, ax = plt.subplots(1, 2, figsize=(13, 5.4), gridspec_kw={"width_ratios": [1.6, 1]})
    ax[0].barh(top.index, top.values * 100, color=[fc[f] for f in fams], height=.65)
    for i, v in enumerate(top.values * 100):
        ax[0].text(v + .1, i, f"{v:.1f}%", va="center", fontsize=7, color=INK)
    ax[0].set_xlabel("share of total split gain (%)")
    ax[0].set_title(f"R1: top {n} features by gain (colour = family)")
    from matplotlib.patches import Patch
    ax[0].legend(handles=[Patch(color=fc[f], label=f) for f in fam_order], fontsize=7.5, loc="lower right")
    fg = imp.groupby(fd.family.reindex(imp.index).fillna("other")).sum().sort_values()
    ax[1].barh(fg.index, fg.values * 100, color="#3987e5", height=.6)
    for i, v in enumerate(fg.values * 100):
        ax[1].text(v + .2, i, f"{v:.1f}%", va="center", fontsize=7, color=INK)
    ax[1].set_title("R1: gain by feature family")
    ax[1].set_xlabel("share of total gain (%)")
    fig.tight_layout()
    return fig


def local_curves():
    L = pd.read_parquet(NB23 / "part_L_preds.parquet")
    L = L[L.split == "holdout"] if "split" in L else L
    figs = [_curves(L, f"{'Precision–recall' if k == 'pr' else 'ROC'}: each bank alone (L), holdout T3", by_bank, BC.get, k) for k in ("pr", "roc")]
    return figs, L


def lift_local_vs_pooled():
    cp = pd.read_csv(NB23 / "comparison_nb23.csv")
    cp["bank"] = cp.bank.map(KEY)
    cp = cp.set_index("bank").reindex(ORDER)
    fig, ax = plt.subplots(1, 2, figsize=(13, 3.8))
    x = np.arange(5)
    ax[0].bar(x - .2, cp.L, .38, color=MC["L"], label="bank alone (L)")
    ax[0].bar(x + .2, cp.R1, .38, color=MC["R1"], label="pooled (R1)")
    for i in x:
        _lab(ax[0], i - .2, cp.L.iloc[i], f"{cp.L.iloc[i]:.3f}")
        _lab(ax[0], i + .2, cp.R1.iloc[i], f"{cp.R1.iloc[i]:.3f}")
    ax[0].set_xticks(x, ORDER); ax[0].set_ylabel("holdout PR-AUC"); ax[0].legend(fontsize=8)
    ax[0].set_title("PR-AUC: each bank alone vs pooled reference")
    rel = (cp.R1 / cp.L - 1) * 100
    ax[1].bar(x, rel, .55, color=[BC[b] for b in ORDER])
    for i, v in enumerate(rel):
        _lab(ax[1], i, max(v, 0), f"{v:+.0f}%")
    ax[1].axhline(0, color=INK, lw=.8)
    ax[1].set_yscale("symlog", linthresh=50)
    ax[1].set_xticks(x, ORDER); ax[1].set_ylabel("relative gain of pooling (%)")
    ax[1].set_title("What pooling could add per bank: R1 / L − 1 (symlog)")
    t = cp[["pos", "L", "R1", "R1-L_ci"]].copy()
    t["R1 − L"] = (cp.R1 - cp.L).round(4)
    return fig, t.round(4)


def fed_pr_grid():
    pr = pd.read_parquet(NB23 / "predictions_nb23.parquet")
    r1 = pd.read_parquet(NB1 / "predictions_R1.parquet")
    r1 = r1[r1.split == "holdout"]
    allp = pd.concat([pr[pr.model.isin(["L", "F", "FP"])][["bank", "y", "p", "model"]], r1[["bank", "y", "p", "model"]]])
    fig, axes = plt.subplots(1, 5, figsize=(16, 3.6), sharey=False)
    for ax, (b, g) in zip(axes, by_bank(allp)):
        for m in ["L", "F", "FP", "R1"]:
            s = g[g.model == m]
            if s.y.nunique() < 2:
                continue
            p, r, _ = precision_recall_curve(s.y, s.p)
            ax.plot(r, p, color=MC[m], lw=1.6 if m != "F" else 2.4, label=f"{m} {average_precision_score(s.y, s.p):.3f}")
        ax.set_title(f"{b} ({int(g[g.model == 'L'].y.sum())} mules)")
        ax.set_xlabel("recall")
        ax.legend(fontsize=7, title="model · AP", title_fontsize=7)
    axes[0].set_ylabel("precision")
    fig.suptitle("Precision–recall per bank on the holdout: alone (L), FedShield (F), F + PSI (FP), pooled (R1)", x=.01, ha="left", fontweight="bold")
    fig.tight_layout()
    return fig


def forest():
    cp = pd.read_csv(NB23 / "comparison_nb23.csv")
    cp["bank"] = cp.bank.map(KEY)
    cp = cp.set_index("bank").reindex(ORDER)
    fig, ax = plt.subplots(figsize=(10, 4))
    rows = []
    specs = [("F-L", "F − L", MC["F"]), ("FP-L", "FP − L", MC["FP"]), ("FP-F", "FP − F", MC["R2"])]
    for i, b in enumerate(ORDER):
        for j, (k, lab, col) in enumerate(specs):
            lo, hi = json.loads(cp.loc[b, f"{k}_ci"])
            v = cp.loc[b, k]
            y = i * 4 + j
            ax.plot([lo, hi], [y, y], color=col, lw=2)
            ax.plot(v, y, "o", color=col, ms=7, mec="white", mew=1.5, label=lab if i == 0 else None)
            rows.append({"bank": b, "contrast": lab, "lift": round(v, 4), "CI low": lo, "CI high": hi, "excludes 0": (lo > 0) or (hi < 0)})
    ax.axvline(0, color=INK, lw=1)
    ax.set_yticks([i * 4 + 1 for i in range(5)], ORDER)
    ax.invert_yaxis()
    ax.set_xlabel("difference in holdout PR-AUC (paired bootstrap, 95% CI, 1,000 resamples)")
    ax.set_title("Lift forest plot: does FedShield beat each bank alone?")
    ax.legend(fontsize=8, loc="lower right")
    return fig, pd.DataFrame(rows).set_index(["bank", "contrast"])


def psi_bars():
    pc = pd.read_csv(NB23 / "psi_coverage.csv")
    pc["bank"] = pc.bank.map(KEY)
    pc = pc.set_index("bank").reindex(ORDER).dropna(how="all")
    cols = ["net_n_other_banks_pan", "net_n_other_banks_aadhaar", "net_n_other_banks_mobile", "net_max_payee_n_banks", "any_network"]
    labs = ["PAN at another bank", "Aadhaar at another bank", "mobile at another bank", "payees span banks", "any cross-bank signal"]
    seq = ["#c6dcf8", "#9cc4f4", "#6aa6ee", "#3987e5", "#1d4f91"]
    fig, ax = plt.subplots(figsize=(12, 3.8))
    w = .16
    for j, (c, l) in enumerate(zip(cols, labs)):
        x = np.arange(len(pc)) + (j - 2) * w
        ax.bar(x, pc[c] * 100, w * .92, color=seq[j], label=l)
        if c == "any_network":
            for xi, v in zip(x, pc[c] * 100):
                _lab(ax, xi, v, f"{v:.0f}%")
    ax.set_xticks(range(len(pc)), pc.index)
    ax.set_ylabel("% of holdout accounts")
    ax.set_ylim(0, 105)
    ax.set_title("PSI coverage: share of holdout accounts with a cross-bank match")
    ax.legend(fontsize=7.5, ncol=5, loc="upper left", bbox_to_anchor=(0, -.08))
    return fig, (pc[cols] * 100).round(1).rename(columns=dict(zip(cols, labs)))


def alerts():
    s = json.load(open(FS / "summary.json"))
    a = pd.DataFrame({BID[b]: v["alerts_T4"] for b, v in s["banks"].items()}).T.reindex(ORDER)
    acc = pd.Series({BID[b]: v["accounts_T4"] for b, v in s["banks"].items()}).reindex(ORDER)
    fig, ax = plt.subplots(figsize=(11, 3.6))
    w = .2
    for j, m in enumerate(["L", "F", "FP", "R1"]):
        x = np.arange(5) + (j - 1.5) * w
        ax.bar(x, a[m], w * .92, color=MC[m], label=m)
        for xi, v in zip(x, a[m]):
            _lab(ax, xi, v, f"{v:,}")
    ax.set_xticks(range(5), ORDER)
    ax.set_ylabel("alerts on T4 (test, unlabelled)")
    ax.set_title("How many accounts each model would flag on T4 at its validation-tuned threshold")
    ax.legend(fontsize=8, ncol=4)
    t = a.copy()
    t.insert(0, "accounts T4", acc.map("{:,.0f}".format))
    for m in ["L", "F", "FP", "R1"]:
        t[f"{m} % flagged"] = (a[m] / acc * 100).round(2)
    return fig, t


def build_timing():
    j = json.load(open(S / "_features_log.json"))
    st = pd.Series(j["steps"]).sort_values()
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.barh(st.index, st.values / 60, color=["#d95926" if v > 3000 else "#3987e5" for v in st.values], height=.6)
    for i, v in enumerate(st.values / 60):
        ax.text(v + 1, i, f"{v:.0f} min", va="center", fontsize=7.5, color=INK)
    ax.set_xlabel("minutes")
    ax.set_title(f"Feature build: {j['runtime_s'] / 3600:.1f} h for {j['rows']:,} rows × {j['cols']} columns (_features_log.json)")
    return fig, st


def folds_rings():
    sp = json.load(open(S / "_split_stats.json"))
    pf = pd.read_csv(S / "positives_per_fold.csv")
    pf["bank"] = pf.bank_id.map(BID)
    pf = pf.set_index("bank").drop(columns="bank_id").reindex(ORDER)
    fig, ax = plt.subplots(1, 2, figsize=(13, 3.8))
    bot = np.zeros(5)
    for b in ORDER:
        ax[0].bar(range(5), pf.loc[b].values, bottom=bot, color=BC[b], label=b, edgecolor="white", linewidth=.6)
        bot += pf.loc[b].values
    for i, v in enumerate(bot):
        _lab(ax[0], i, v, f"{v:.0f}")
    ax[0].set_xticks(range(5), [f"fold {i}" + (" (val)" if i == 4 else "") for i in range(5)])
    ax[0].set_ylabel("positives in the training sample")
    ax[0].set_title("Positives per fold, stacked by bank: every bank in every fold")
    ax[0].legend(fontsize=7.5, ncol=5, loc="upper left", bbox_to_anchor=(0, -.1))
    vals = [sp["n_rings"], sp["rings_multi_bank"]]
    ax[1].barh(["all rings", "rings spanning 2+ banks"], vals, color=["#8a94a6", "#3987e5"], height=.5)
    for i, v in enumerate(vals):
        ax[1].text(v, i, f" {v:,}", va="center", fontsize=8, color=INK)
    ax[1].set_title(f"Rings: largest has {sp['largest_ring']} customers; {sp['pos_share_multi_bank_rings'] * 100:.0f}% of positives sit in multi-bank rings")
    ax[1].set_xlim(0, sp["n_rings"] * 1.25)
    return fig, pf
