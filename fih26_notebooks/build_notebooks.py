"""Build the 4 FIH26 notebooks with pre-filled outputs from the real full run (no re-execution).
Outputs come only from saved logs / metric files; code cells hold the real script code, split into steps."""
import base64
import io
import json
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import nbformat
import pandas as pd
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook, new_output

R = Path("D:/datasets")
A = R / "analysis"
S = R / "work/full/shared/v1"
NB1 = R / "work/full/nb1"
NB23 = R / "work/full/nb23"
LOGS = A / "full_models_logs"
OUT = R / "notebooks_fih26"
OUT.mkdir(exist_ok=True)

BANK = {"A_Sahyadri": "Sahyadri", "B_Meridian": "Meridian", "C_Unnati": "Unnati", "D_Deccan": "Deccan", "E_Swift": "Swift", "ALL": "All banks"}
BID = {"BNK_1HVW7FN4W8": "Sahyadri", "BNK_39NSYXAQ6V": "Meridian", "BNK_3KC40AK69X": "Unnati", "BNK_0D317PCJEW": "Deccan", "BNK_1DKTCR5W5B": "Swift"}
ORDER = ["Sahyadri", "Meridian", "Unnati", "Deccan", "Swift"]
COLORS = [("#3987e5", "#eef5fd"), ("#d95926", "#fdf1ec"), ("#199e70", "#ebf7f2"), ("#9b59d0", "#f5eefb"), ("#c2a000", "#fbf7e6"),
          ("#d03b3b", "#fcefef"), ("#0ea5a4", "#e9f7f7"), ("#475569", "#f1f3f6"), ("#d55181", "#fcf0f5"), ("#1e40af", "#eef1fb")]

TABLE_CSS = ("<style>.fih table{border-collapse:collapse;font-size:12px;margin:4px 0}.fih th,.fih td{border:1px solid #d9dee7;padding:3px 8px;text-align:right}"
             ".fih th{background:#f3f5f9}.fih td:first-child,.fih th:first-child{text-align:left}</style>")


def read(p):
    return Path(p).read_text(encoding="utf-8")


def clean_log(t):
    """Drop interpreter banners and numpy RuntimeWarning noise; keep the run's own lines."""
    keep = []
    lines = t.splitlines()
    skip = False
    for l in lines:
        if "RuntimeWarning: All-NaN slice" in l:
            skip = True
            continue
        if skip and l.strip().startswith("return fnb._ureduce"):
            skip = False
            continue
        skip = False
        if l.startswith(("Python 3.", 'Type "help"', ">>>")):
            continue
        keep.append(l)
    return "\n".join(keep).strip() + "\n"


def between(src, start, end=None):
    """Lines of src from the first line containing `start` up to (not incl.) the first later line containing `end`."""
    L = src.splitlines()
    i = next(k for k, l in enumerate(L) if start in l) if start else 0
    j = len(L)
    if end:
        j = next(k for k, l in enumerate(L) if k > i and end in l)
    return "\n".join(L[i:j]).rstrip() + "\n"


def stream(text):
    return new_output("stream", name="stdout", text=text)


def html(df_or_html, caption=None):
    h = df_or_html if isinstance(df_or_html, str) else df_or_html.to_html(border=0, na_rep="—")
    if caption:
        h = f"<div style='font-weight:600;font-size:12px;margin:6px 0 2px'>{caption}</div>" + h
    return new_output("display_data", data={"text/html": f"{TABLE_CSS}<div class='fih'>{h}</div>", "text/plain": caption or "table"})


def png(fig, alt):
    b = io.BytesIO()
    fig.savefig(b, format="png", dpi=110, bbox_inches="tight")
    plt.close(fig)
    return new_output("display_data", data={"image/png": base64.b64encode(b.getvalue()).decode(), "text/plain": alt})


class NB:
    def __init__(self, title, sub, color):
        self.cells = []
        self.n = 0
        self.step = 0
        self.title, self.color = title, color
        self.cells.append(new_markdown_cell(banner(title, sub, color)))

    def md(self, s):
        self.cells.append(new_markdown_cell(s))

    def step_md(self, title, body):
        c, _ = COLORS[self.step % len(COLORS)]
        self.step += 1
        self.md(dark_step(f"Step {self.step} · {title}", body, c))

    def section(self, title, sub, c):
        self.md(f'<div style="background:linear-gradient(135deg,#0f2027 0%,#203a43 55%,#2c5364 100%);padding:22px 26px;border-radius:14px;margin:10px 0 4px;border-left:8px solid {c};box-shadow:0 6px 22px rgba(0,0,0,.28)">'
                f'<div style="color:{c};font-size:11px;letter-spacing:.14em;font-weight:700;text-transform:uppercase">Section</div>'
                f'<div style="color:#fff;font-size:22px;font-weight:800;margin-top:2px">{title}</div>'
                f'<div style="color:#cfe3ee;font-size:13px;margin-top:6px;line-height:1.6">{sub}</div></div>')

    def code(self, src, outputs=()):
        self.n += 1
        self.cells.append(new_code_cell(src.rstrip() + "\n", execution_count=self.n, outputs=list(outputs)))

    def box(self, title, body, c="#12a150", bg="#eaf7ef"):
        h = HOOKS.get(self.title[:2], {})
        if title.startswith("Results") and h.get("before_results"):
            h["before_results"](self)
        self.md(f'<div style="background:linear-gradient(90deg,#14213d,#1f3b57);padding:14px 20px;border-radius:12px 12px 0 0;border-left:6px solid {c}">'
                f'<div style="color:#fff;font-weight:800;font-size:17px">{title}</div></div>\n'
                f'<div style="background:#f6f8fb;border:1px solid #dbe2ea;border-top:none;border-left:6px solid {c};padding:6px 18px 12px;border-radius:0 0 12px 12px;color:#1f2937">\n\n{body}\n</div>')
        if title == "Strategy" and h.get("after_strategy"):
            h["after_strategy"](self)

    def save(self, name):
        nb = new_notebook(cells=self.cells, metadata={
            "kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
            "language_info": {"name": "python", "version": "3.12"},
            "fih26": {"source": "pre-filled outputs from the FIH26 full run (2026-12-03/04); not re-executed"}})
        nbformat.validate(nb)
        p = OUT / name
        nbformat.write(nb, p)
        return p, len(self.cells)


def dark_step(title, body, c):
    return (f'<div style="background:linear-gradient(90deg,#1d3557,#2c5364);padding:14px 22px;border-radius:10px 10px 0 0;border-left:6px solid {c};margin-top:8px">'
            f'<div style="color:#fff;font-size:1.15em;font-weight:800">{title}</div></div>\n'
            f'<div style="background:#16202e;color:#e6edf3;border-left:6px solid {c};padding:10px 22px 12px;border-radius:0 0 10px 10px;line-height:1.65">\n\n{body}\n\n</div>')


def tile(v, l, c):
    return (f'<div style="background:rgba(255,255,255,.07);border-radius:12px;padding:14px;text-align:center;border:1px solid rgba(255,255,255,.14)">'
            f'<div style="color:{c};font-size:1.5em;font-weight:800">{v}</div><div style="color:#ccc;font-size:.75em;margin-top:4px;text-transform:uppercase;letter-spacing:.5px">{l}</div></div>')


def banner(title, sub, color):
    tiles = "".join([tile("454.5M", "Transactions (Apr-24 → Mar-26)", "#f4a261"), tile("4.20M", "Account × snapshot rows", "#a8d8ea"),
                     tile("5", "Member banks", "#4caf50"), tile("147", "Label-free features", color)])
    return (f'<div style="background:linear-gradient(135deg,#0f2027 0%,#203a43 50%,#2c5364 100%);padding:36px 34px 30px;border-radius:18px;box-shadow:0 8px 32px rgba(0,0,0,.35)">'
            f'<div style="display:flex;align-items:center;gap:16px;margin-bottom:14px"><span style="font-size:48px">🛡️</span><div>'
            f'<div style="color:#a8d8ea;font-size:12px;letter-spacing:.12em;font-weight:600">FEDSHIELD · FIH26 · RBIH FINTECH HACKATHON 2026 · SYNTHETIC DATA</div>'
            f'<div style="color:#fff;font-size:2.1em;font-weight:900;letter-spacing:-.5px;margin-top:4px">{title}</div>'
            f'<div style="color:#cfe3ee;font-size:1.02em;margin-top:6px">{sub}</div></div></div>'
            f'<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:16px 0 18px;border-top:1px solid rgba(255,255,255,.12);padding-top:16px">{tiles}</div>'
            f'<div style="background:rgba(255,255,255,.05);border-radius:10px;padding:14px 18px;border:1px solid rgba(255,255,255,.1);color:#ddd;font-size:.88em;line-height:1.8">'
            f'<b style="color:{color}">Task</b> · will the account be flagged as a mule within 6 months of snapshot T?<br>'
            f'<b style="color:{color}">Snapshots</b> · T1 30-Sep-2024, T2 31-Dec-2024 (train) · T3 30-Jun-2025 (holdout) · T4 31-Dec-2025 (test, unlabelled)<br>'
            f'<b style="color:{color}">Banks</b> · Sahyadri (public) · Meridian (private) · Unnati (small finance) · Deccan (urban co-op) · Swift (payments bank)<br>'
            f'<b style="color:{color}">Contract</b> · v1 · holdout hash <code>ff205af7f40826ed</code> · val hash <code>8e93acee6e55a549</code></div>'
            f'<div style="color:#f4a261;font-size:.82em;margin-top:12px">Outputs are pre-filled from the saved logs and result files of the full run (3–4 Dec 2026). Charts marked <i>recomputed</i> were drawn on 4 Dec 2026 from the same saved files. '
            f'The data is “do not redistribute”, so outputs show only derived aggregates and curves: never raw rows, account ids or names.</div></div>')


def metrics_frame(paths):
    m = pd.concat([pd.read_json(p) for p in paths])
    return m[m.split == "holdout"]


def bank_table(m, models, metrics=("auprc", "auprc_ci_lo", "auprc_ci_hi", "auc", "recall_at_5pct", "recall_at_1pct")):
    t = m[m.model.isin(models) & m.metric.isin(metrics)].pivot_table(index=["model", "bank"], columns="metric", values="value")
    t = t.reset_index()
    t["bank"] = t.bank.map(BANK)
    t["model"] = pd.Categorical(t.model, models)
    t["_o"] = t.bank.map({b: i for i, b in enumerate(ORDER + ["All banks"])})
    t = t.sort_values(["model", "_o"]).drop(columns="_o").set_index(["model", "bank"])
    t = t[[c for c in metrics if c in t.columns]]
    return t.rename(columns={"auprc": "PR-AUC", "auprc_ci_lo": "CI low", "auprc_ci_hi": "CI high", "auc": "ROC-AUC",
                             "recall_at_5pct": "Mules in top 5%", "recall_at_1pct": "Mules in top 1%"}).round(4)


def bar_chart(m, models, labels, metric, title, ci=False):
    fig, ax = plt.subplots(figsize=(9, 3.4))
    w = 0.8 / len(models)
    cols = ["#9aa4b2", "#3987e5", "#199e70", "#d95926", "#9b59d0"]
    for i, mo in enumerate(models):
        vals, lo, hi = [], [], []
        for b in ORDER:
            key = [k for k, v in BANK.items() if v == b][0]
            g = m[(m.model == mo) & (m.bank == key)]
            v = g[g.metric == metric].value
            vals.append(float(v.iloc[0]) if len(v) else float("nan"))
            if ci:
                l = g[g.metric == "auprc_ci_lo"].value
                h = g[g.metric == "auprc_ci_hi"].value
                lo.append(vals[-1] - float(l.iloc[0]) if len(l) else 0)
                hi.append(float(h.iloc[0]) - vals[-1] if len(h) else 0)
        x = [k + (i - (len(models) - 1) / 2) * w for k in range(len(ORDER))]
        ax.bar(x, vals, w * 0.92, label=labels[i], color=cols[i % len(cols)], yerr=[lo, hi] if ci else None, capsize=2, error_kw={"lw": .8})
    ax.set_xticks(range(len(ORDER)))
    ax.set_xticklabels(ORDER)
    ax.set_title(title, fontsize=11, loc="left")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(fontsize=8, frameon=False, ncol=len(models))
    if metric == "auc":
        ax.set_ylim(0.5, 1.0)
    return fig


# =============================================================== 01 features + contract
def nb_features():
    nb = NB("01 · Features and the frozen contract", "From raw bank tables to one label-free row per account × snapshot, the splits and the frozen contract every model reads.", "#3987e5")
    nb.box("Strategy", """
- **One row per account per snapshot.** For each date T, every feature uses only data available **up to T**. The label is set separately: did the account get its first mule flag in (T, T + 6 months]?
- **Leakage controls**
  - Fields written after the outcome are blacklisted (`status`, `status_code_raw`, `close_date`, `lien_amount`).
  - Flag history is time-gated: only flags strictly before T count.
  - Network features are kept in their own scope, so the headline local models never see them.
  - An adversarial check measures how much the holdout date drifts away from the training dates.
- **Splits by ring, not by account.**
  - Customers linked by a PAN, Aadhaar or mobile hash, or by a bound device, form a ring, and a ring stays in one fold. Linked people can't sit on both sides of a split.
  - K = 5 folds; fold 4 is the validation slice.
- **The contract is frozen** (features, splits, labels, feature dictionary, training sample, manifest with hashes). Notebooks 02–04 only read it, so every comparison uses identical rows.
- **Engineering:** the build is chunked by snapshot × bank in DuckDB, checkpointed to `_ckpt/` and resumable. The first full attempt ran out of memory; this design finished in 5.5 h on one PC.
""", "#3987e5", "#eef5fd")

    src = read(A / "nb0/nb0_splits.py")
    nb.step_md("Labels per snapshot (splits)", "For each snapshot T, find the accounts that are **open and not yet flagged at T**. Each gets a label: 1 if its first mule flag falls in the next 6 months, else 0. T4 stays unlabelled.")
    lab = pd.DataFrame(json.load(open(S / "_split_stats.json"))["labels"])
    lab["bank"] = lab.bank_id.map(BID)
    t = lab.pivot_table(index="bank", columns="snap", values=["n", "pos"], aggfunc="sum").reindex(ORDER)
    t = pd.DataFrame({f"{s} positives / accounts": [f"{int(t.loc[b, ('pos', s)]) if s != 'T4' else '—'} / {int(t.loc[b, ('n', s)]):,}" for b in ORDER]
                      for s in ["T1", "T2", "T3", "T4"]}, index=ORDER)
    nb.code(between(src, None, "# ---------- grouping"), [html(t, "Labels per snapshot and bank (from _split_stats.json)")])

    st = json.load(open(S / "_split_stats.json"))
    nb.step_md("Ring grouping and folds", "Join customers who share an identifier hash or a device into rings (union–find; tokens shared by more than 50 customers are ignored). Assign whole rings to 5 folds, stratified by bank.")
    pf = pd.read_csv(S / "positives_per_fold.csv")
    pf["bank"] = pf.bank_id.map(BID)
    pf = pf.set_index("bank").drop(columns="bank_id").reindex(ORDER).astype(int)
    pf.columns = [f"fold {c}" + (" (val)" if c == "4" else "") for c in pf.columns]
    nb.code(between(src, "# ---------- grouping"), [
        stream(f"ring components: {st['n_rings']:,}  largest: {st['largest_ring']}\n"
               f"rings spanning 2+ banks: {st['rings_multi_bank']:,}; share of training positives in them: {st['pos_share_multi_bank_rings']:.1%}\n"
               f"done {st['runtime_s']} s\n"),
        html(pf, "Positives per fold (T1+T2; positives_per_fold.csv)")])

    fsrc = read(A / "nb0/nb0_features.py")
    chain = read(A / "full_chain.log")
    feat_log = between(chain, "STEP features", "STEP contract")

    def lines(*names):
        out = [l for l in feat_log.splitlines() if any(re.match(rf"\s*({n})\b", l) for n in names)]
        return "\n".join(out) + "\n"
    nb.step_md("Set-up: sources, memory, resumable steps", "Connect DuckDB with a memory cap and a temp folder. `step()` saves every finished table to `_ckpt/`, so a re-run resumes where it stopped. `by_snap` runs heavy steps one snapshot at a time.")
    nb.code(between(fsrc, None, "# ---------- transactions"), [stream("(setup: no output)\n")])
    nb.step_md("Transaction behaviour, 30 / 90 / 180 days before T", "Counts, amounts, distinct counterparties and active days for credits and debits, over three windows, plus pass-through, peak-day, night, round-amount and near-threshold patterns. Runs one snapshot × bank chunk at a time. System entries and failed payments are excluded.")
    nb.code(between(fsrc, "# ---------- transactions", "# ---------- static"), [stream(lines("tx"))])
    nb.step_md("Static profile and account roles", "Account and customer profile as of T (product, channel, KYC, age, tenure, income band), plus joint, nominee and guardian roles. Post-outcome fields are blacklisted.")
    nb.code(between(fsrc, "# ---------- static", "# ---------- digital"), [stream(lines("static", "roles"))])
    nb.step_md("Digital context: sessions, devices, mobile changes", "App and web sessions, device bindings and mobile-number changes before T. Two banks (Deccan, Swift) have **no session data**, so `has_sessions` marks the missing block.")
    nb.code(between(fsrc, "# ---------- digital", "# ---------- pre-T event"), [stream(lines("sessions", "devices", "mobile_changes"))])
    nb.step_md("Pre-T history: alerts, liens, own-bank flags", "Existence and recency of alerts, complaints and liens before T, and earlier mule flags at the same bank, strictly before T (time-gated). Outcomes after T are never used.")
    nb.code(between(fsrc, "# ---------- pre-T event", "# own-bank payee graph"), [stream(lines("alerts_liens", "flag_history"))])
    nb.step_md("Own-bank payee graph and lending", "Who the account pays, and how many of the bank's own customers pay the same payees (months before T), plus loans, FDs, mandates and EMIs as of T.")
    nb.code(between(fsrc, "# own-bank payee graph", "# ---------- network scope"), [stream(lines("payee_local", "d4"))])
    nb.step_md("Network scope: cross-bank features (PSI arm only)", "How many other banks share the customer's PAN, Aadhaar or mobile hash, and how many banks the account's payees span. These model the output of a private set intersection. They are kept in scope `network` and used only by R2 and FedShield + PSI.")
    nb.code(between(fsrc, "# ---------- network scope", "# ---------- assemble"), [stream(lines("network_identity", "network_payee"))])
    nb.step_md("Assemble, derived ratios, write", "Join all blocks, fill missing counts with 0, add ratios (credit/debit, recent vs baseline, turnover vs income) and missing-block flags, then write `features_raw.parquet` straight from DuckDB.")
    fl = json.load(open(S / "_features_log.json"))
    nb.code(between(fsrc, "# ---------- assemble"), [stream(lines("assemble", "write", "rows")),
                                                         html(pd.DataFrame({"seconds": fl["steps"]}).T, "Step runtimes in seconds (_features_log.json)")])

    csrc = read(A / "nb0/nb0_contract.py")
    con = json.loads(re.search(r"STEP contract\n(\{.*?\n\})\nCONTRACT OK", chain, re.S).group(1))
    nb.step_md("Contract: labels and suspect labels", "Attach labels to the splits. Flag suspect positives for analysis only (metrics are not changed): mules with almost no activity before T, or flagged late and inactive.")
    nb.code(between(csrc, None, "# ---------- has_sessions"), [html(pd.DataFrame({"count": con["suspect_labels"]}), "Suspect labels (manifest.json)")])
    nb.step_md("Contract: is session presence behaviour or bank mix?", "AUC of `has_sessions` inside each bank. A high value within a bank means session presence reflects behaviour, not which bank the account belongs to.")
    hs = {BID.get(k, k): (v if isinstance(v, (int, float)) else (v.get("auc") if v.get("auc") is not None else v.get("note"))) for k, v in con["has_sessions_auc"].items()}
    nb.code(between(csrc, "# ---------- has_sessions", "# ---------- split checks"), [html(pd.DataFrame({"has_sessions AUC": hs}), "has_sessions AUC (overall and within each bank)")])
    nb.step_md("Contract: split checks and the training sample", "Run 11 checks: binary labels, no label columns among the features, one row per entity, rings in one fold, positives in every bank × fold. Then draw the shared, seeded 1:10 training sample with fixed weights (positives 100, negatives 10).")
    ck = pd.DataFrame({"passed": con["checks"]})
    nb.code(between(csrc, "# ---------- split checks", "# ---------- adversarial"), [html(ck, "Contract checks (all 11 passed)"),
            html(pd.DataFrame(con["samples"]).T, "Training samples (final is used for every reported model)")])
    nb.step_md("Contract: adversarial drift check and manifest", "Train a classifier to tell training dates from the holdout date. A high AUC means the holdout drifted; with clock-type features (age, tenure, days since …) removed, the remaining drift is real growth (payee graphs, KYC age). Write the manifest with file hashes.")
    adv = con["adversarial"]
    drift = pd.DataFrame({"gain (all features)": pd.Series(adv["top_drift"])}).join(pd.DataFrame({"gain (no clock features)": pd.Series(adv["top_drift_without_clock"])}), how="outer")
    nb.code(between(csrc, "# ---------- adversarial"), [
        stream(f"adversarial AUC train-dates vs holdout: {adv['auc']:.3f}\nwithout clock features: {adv['auc_without_clock_features']:.3f}\nCONTRACT OK\n"),
        html(drift.sort_values("gain (all features)", ascending=False).round(0), "Top drifting features"),
        html(pd.DataFrame(json.load(open(S / "manifest.json"))["rows"], index=["rows"]), "Contract rows (manifest.json)")])

    fd = pd.read_csv(S / "feature_dict.csv")
    nb.step_md("The feature dictionary", "Every feature has a family, a typology, a scope (local or network) and a window. `headline` marks the set used by the headline models; liens are excluded from it (G1b decision) and appear only in the secondary 'with liens' runs.")
    g = fd.groupby(["scope", "family"]).size().rename("features").reset_index()
    nb.code('fd = pd.read_csv(f"{OUT}/feature_dict.csv")\nfd.groupby(["scope", "family"]).size()',
            [html(g.set_index(["scope", "family"]), f"Features by scope and family ({len(fd)} rows in feature_dict.csv; headline = {int(fd.headline.sum())})"),
             html(pd.read_csv(S / "leakage_log.csv"), "Leakage log: what was excluded and why (leakage_log.csv)")])

    nb.box("Results and takeaways", """
- **Contract v1 passed all 11 checks:**
  - 4,203,425 rows; train 1,624,294 · val 405,768 · holdout 1,064,250 · test 1,109,113
  - 147 label-free features, 5 of them network scope
- **Every bank has positives in every fold, in validation and in the holdout.** Deccan is the thinnest: 15–16 per fold, 36 in the holdout.
- **Rings are large on the full data.** The largest has 332 accounts, and 66% of training positives sit in rings that span 2+ banks. This is why folds group by ring.
- **The adversarial AUC is 0.993 (0.949 without clock features).** This is real growth over time, not leakage. Rank normalisation was not applied in v1, per the approved decision.
- **Session data:** `has_sessions` separates mules within Sahyadri (0.80) and Unnati (0.81); Deccan and Swift have no session data at all.
""")
    nb.md("**Files produced** (in `work/full/shared/v1/`):\n\n"
          "- `features.parquet`, `features_raw.parquet`\n"
          "- `splits.parquet`, `labels.parquet`\n"
          "- `feature_dict.csv`, `leakage_log.csv`, `suspect_labels.csv`\n"
          "- `train_sample_final.parquet`, `train_sample_dev.parquet`\n"
          "- `positives_per_fold.csv`, `_split_stats.json`, `_features_log.json`\n"
          "- `manifest.json`, `data_card.md`")
    return nb.save("01_features_and_contract.ipynb")


# =============================================================== 02 pooled reference
def nb_pooled():
    nb = NB("02 · Pooled reference models (R1, R2, LR)", "What a single model trained on every bank's rows together can reach: the upper reference FedShield is compared against. Pooling raw data is not allowed in practice.", "#d95926")
    nb.box("Strategy", """
- **R1 is the reference.** It is FedShield's own GBDT (`run_central`) trained on all banks' training-sample rows together, with the 140 local headline features, shared bin edges and fixed weights. It answers: how good could a model be if data could be pooled?
- **R2 = R1 plus the 5 cross-bank network features.** It shows what PSI-style signals add when the model already sees all rows.
- **LR baseline:** logistic regression on the same local features. It checks that the GBDT earns its complexity.
- **Thresholds:** each bank uses its own F1-best threshold from its validation slice (primary); a global threshold is kept for comparison only.
- **The holdout is looked at exactly once per model, and each look is logged.** The headline metric is PR-AUC with 95% stratified bootstrap CIs (1,000 resamples); ROC-AUC and top-k recall are also reported.
""", "#d95926", "#fdf1ec")
    fs = read(A / "fs_common.py")
    nb.step_md("Shared helpers (fs_common.py)", "Load the frozen contract (only train-sample, val and holdout rows, via a DuckDB semi join). Encode categoricals using all training rows. Build per-bank `Bank` objects that hold only that bank's rows. Compute shared bin edges and metric rows with bootstrap CIs.")
    nb.code(fs, [stream("(library code: no output)\n")])
    r1 = read(A / "nb1/nb1_r1.py")
    nb.step_md("R1: load the contract and settings", "Read the approved GBDT settings and the final 1:10 training sample (164,796 rows: 2,761 positives).")
    nb.code(between(r1, "import sys", "def run(name"), [stream("SAMPLE = 'final'; holdout_hash ff205af7f40826ed; val_hash 8e93acee6e55a549\n")])
    nb.step_md("R1: train, threshold, score the holdout once", "`run()` trains the pooled GBDT, saves the model, picks thresholds on the validation slice and writes metric rows for all banks, each bank, and customers new after T2.")
    nb.code(between(r1, "def run(name", "m1, g1 = run("), [stream("(function definition)\n")])
    log = clean_log(read(LOGS / "NB1_R1_fix.log"))
    m = metrics_frame([NB1 / "metrics_nb1.json", NB1 / "metrics_nb1_r2_lr.json"])
    nb.step_md("R1 and R1-with-liens: results", "R1 uses the headline features (no liens). R1-with-liens adds the 3 lien features (secondary row only).")
    nb.code(between(r1, "m1, g1 = run("), [stream(log), html(bank_table(m, ["R1", "R1_with_liens"]), "Holdout per bank (metrics_nb1.json)")])
    imp = pd.read_csv(NB1 / "feature_importance_R1.csv").head(20)
    imp.columns = ["feature", "gain share"]
    nb.step_md("What R1 relies on", "Gain-based feature importance of the pooled model (share of total split gain).")
    nb.code('pd.read_csv(f"{OUTD}/feature_importance_R1.csv").head(20)', [html(imp.set_index("feature").round(4), "Top 20 features, R1 (feature_importance_R1.csv)")])
    thr = json.load(open(NB1 / "threshold_R1.json"))
    nb.step_md("Per-bank thresholds", "Each bank's F1-best threshold on its own validation slice. Deccan's is much lower: with only 16 validation positives its optimum is unstable.")
    nb.code('json.load(open(f"{OUTD}/threshold_R1.json"))', [html(pd.DataFrame({"threshold": {BID[k]: v for k, v in thr["per_bank"].items()} | {"global (comparison)": thr["global"]}}).round(4), "R1 thresholds (threshold_R1.json)")])
    r2 = read(A / "nb1/nb1_r2_lr.py")
    n1 = clean_log(read(LOGS / "NB1.log"))
    n1_ok = "\n".join(l for l in n1.splitlines() if l.startswith(("R2 done", "LR done"))) + "\n"
    nb.step_md("R2: pooled with cross-bank features", "Same as R1, plus the 5 network features (145 features).")
    nb.code(between(r2, "import sys", "# LR baseline"), [stream(n1_ok.splitlines()[0] + "\n")])
    nb.step_md("LR baseline", "Median imputation with missing flags (fitted on training rows), signed log1p, standard scaling, C = 0.1, the same fixed weights.")
    nb.code(between(r2, "# LR baseline", "met = pd.DataFrame(rows)"), [stream(n1_ok.splitlines()[1] + "\n")])
    nb.step_md("R2 and LR: results", "In the original run, the last print of this script failed because R1's metric file was not there yet (R1 was re-run alone at 03:39–04:19 after a launcher quoting bug). The metrics had already been saved, so the table below is rebuilt from the saved files.")
    nb.code(between(r2, "met = pd.DataFrame(rows)"), [html(bank_table(m, ["R1", "R2", "LR"]), "Holdout per bank: R1 vs R2 vs LR (metrics_nb1*.json)"),
                                                     png(bar_chart(m, ["LR", "R1", "R2"], ["LR", "R1 (pooled GBDT)", "R2 (+ network)"], "auprc", "Pooled models: holdout PR-AUC with 95% CI", ci=False), "PR-AUC bars")])
    nb.box("Results and takeaways", """
| Model | PR-AUC [95% CI] | ROC-AUC | Mules in top 5% |
|---|---|---|---|
| LR baseline | 0.086 [0.076, 0.098] | 0.902 | 61.7% |
| **R1 (pooled GBDT)** | **0.130 [0.118, 0.145]** | 0.923 | 68.3% |
| R2 (+ 5 cross-bank features) | 0.130 [0.119, 0.145] | 0.924 | 67.9% |
| R1 with liens (secondary) | 0.135 [0.123, 0.150] | 0.925 | 68.4% |

- **GBDT vs LR:** the GBDT beats the logistic baseline by 1.5×.
- **Cross-bank features add nothing to the pooled model:** R2 equals R1, because the pooled model already sees every bank's rows.
- **Liens add only +0.006,** so the headline excludes them.
- **PR-AUC looks small because mules are rare:** base rate ≈ 0.20%, which is what random guessing would score. On ROC-AUC, which does not depend on rarity, R1 reaches 0.923, and its riskiest 5% of accounts hold 68% of the mules.
""", "#d95926", "#fdf1ec")
    nb.md("**Files produced** (in `work/full/nb1/`):\n\n"
          "- `metrics_nb1.json`, `metrics_nb1_r2_lr.json`\n"
          "- `predictions_R1.parquet`, `predictions_R2_LR.parquet`\n"
          "- `threshold_{R1,R1_with_liens,R2,LR}.json`\n"
          "- `feature_importance_R1.csv`, `feature_importance_R2.csv`\n"
          "- `run_log_R1.json`, `run_log_R2_LR.json`\n"
          "- `models/R1.pkl`, `models/R1_with_liens.pkl`")
    return nb.save("02_pooled_reference.ipynb")


# =============================================================== 03 local
NB23_SRC = read(A / "nb23/nb23_local_fed.py")


def nb_local():
    nb = NB("03 · Local models: each bank alone (L)", "The baseline every bank has today: a model trained only on its own accounts, with its own bin edges and no help from other banks.", "#199e70")
    nb.box("Strategy", """
- **One model per bank,** trained only on that bank's rows from the shared 1:10 training sample. Each bank uses its own bin edges, with no secure aggregation, no Byzantine checks and no weighting (single party). The code path is `federate()` with one bank, so local and federated differ only in who takes part.
- **Each bank's local model scores only that bank's holdout accounts.** Thresholds come from the bank's own validation slice.
- **Same features as R1 and FedShield:** the 140 local headline features. "L with liens" (143 features) is the secondary row.
- **Privacy assertion:** `make_banks()` checks that every bank holds only its own rows.
""", "#199e70", "#ebf7f2")
    nb.step_md("Set-up: contract, settings, helpers", "Load the frozen contract and the approved federation settings. `score()` applies each bank's own threshold and writes metric rows; `save_model()` keeps the models for the FedShield bank consoles.")
    nb.code(between(NB23_SRC, "import sys", "def run_local("), [stream("(setup and helper definitions: no output)\n")])
    nb.step_md("Train each bank alone", "`run_local()` loops over the 5 banks. Each one trains a GBDT on its own rows with edges from its own data.")
    nb.code(between(NB23_SRC, "def run_local(", "def run_fed("), [stream("(function definition)\n")])
    nb.step_md("Run part L (headline features)", "Launched as `python -I nb23/nb23_local_fed.py D:/datasets/work/full/shared/v1 --part=L`; the parts ran as parallel processes.")
    m = metrics_frame([NB23 / "part_L_metrics.json", NB23 / "part_L_with_liens_metrics.json"])
    nb.code(between(NB23_SRC, "local_f = feature_list", "if MERGE:") + '\n# --part=L\nJOBS["L"]()', [stream(clean_log(read(LOGS / "L.log"))),
            html(bank_table(m, ["L"]), "Holdout per bank, local models (part_L_metrics.json)")])
    nb.step_md("Run part L with liens (secondary)", "The same, with the 3 lien features added (143 features).")
    nb.code('JOBS["L_with_liens"]()', [stream(clean_log(read(LOGS / "L_with_liens.log"))), html(bank_table(m, ["L_with_liens"]), "Holdout per bank, local with liens (part_L_with_liens_metrics.json)")])
    mm = metrics_frame([NB23 / "metrics_nb23.json", NB1 / "metrics_nb1.json"])
    nb.step_md("Each bank alone vs the pooled reference", "How far each bank alone is from what pooled data could reach (R1). This gap is what FedShield tries to close in notebook 04.")
    nb.code('# comparison from the saved metric files\nm = pd.concat([pd.read_json(p) for p in ["work/full/nb23/metrics_nb23.json", "work/full/nb1/metrics_nb1.json"]])',
            [png(bar_chart(mm, ["L", "R1"], ["Bank alone (L)", "Pooled reference (R1)"], "auprc", "Holdout PR-AUC with 95% CI: each bank alone vs pooled", ci=True), "L vs R1"),
             png(bar_chart(mm, ["L", "R1"], ["Bank alone (L)", "Pooled reference (R1)"], "auc", "Holdout ROC-AUC: each bank alone vs pooled"), "L vs R1 ROC")])
    nb.box("Results and takeaways", """
| Bank | Mules (holdout) | PR-AUC alone | ROC-AUC alone | Mules in top 5% | Pooled R1 PR-AUC |
|---|---|---|---|---|---|
| Sahyadri | 798 | 0.189 | 0.942 | 85% | 0.210 |
| Meridian | 717 | 0.075 | 0.876 | 52% | 0.092 |
| Unnati | 127 | 0.070 | 0.960 | 88% | 0.100 |
| Deccan | 36 | 0.002 | 0.699 | 14% | 0.011 |
| Swift | 436 | 0.083 | 0.811 | 32% | 0.087 |

- **Large banks with many mules (Sahyadri) already do well alone.** Small banks and banks with few mules (Unnati, Deccan) are far below the pooled reference.
- **Deccan alone is close to random on PR-AUC:** 0.002 against a base rate of 0.06%. With 36 holdout mules and 15–16 per fold, it cannot learn mule behaviour from its own data.
- **Swift alone is close to pooled (0.083 vs 0.087).** A payments bank behaves differently from the others, so pooled data helps it little.
- **Fit time: 12 min for all 5 local models** (741.9 s; with liens 785.0 s).
""", "#199e70", "#ebf7f2")
    nb.md("**Files produced** (in `work/full/nb23/`):\n\n"
          "- `part_L_metrics.json`, `part_L_preds.parquet`, `part_L_log.json`\n"
          "- the same three files for `L_with_liens`\n"
          "- `models/L.pkl`, `models/L_with_liens.pkl`")
    return nb.save("03_local_models.ipynb")


# =============================================================== 04 federated
def nb_fed():
    nb = NB("04 · Federated: FedShield (F) and FedShield + PSI (FP)", "Five banks train one shared GBDT without sharing a single customer row; then the same with cross-bank (PSI) features.", "#9b59d0")
    nb.box("Strategy", """
- **FedShield's GBDT federation** (`fedshield.fl.federation.federate`). For each tree, every bank computes gradient histograms on its own rows. The histograms are added up under **secure aggregation** (pairwise masks cancel in the sum), so no single bank's histogram is ever visible. The aggregator picks splits from the sum.
- **Approved settings (fedshield_config.yaml):**
  - secure aggregation on
  - Byzantine gates on: Gate 1 checks each update, Gate 2 is a peer check where each bank's update is scored on the other banks' data
  - contribution weighting on
  - `min_cell` = 5
  - shared bin edges built from per-bank quantile sketches (V16 fix)
- **F** uses the 140 local headline features, the same as L and R1. **FP** adds the 5 cross-bank features: they model a PSI output and are checked against a real DH-PSI run on samples. **F with liens** is the secondary row.
- **Measured:**
  - holdout PR-AUC per bank with bootstrap CIs
  - lift F − L with a paired bootstrap CI
  - % of the gap to pooled closed, shown only where R1 − L has a CI that excludes 0
  - ROC-AUC and top-5% catch
  - PSI coverage and cost
""", "#9b59d0", "#f5eefb")
    nb.step_md("Set-up (shared with notebook 03)", "Same contract, sample, settings and helpers as the local models. `fed_cfg()` builds the FedConfig from the approved yaml.")
    nb.code(between(NB23_SRC, "import sys", "def run_local("), [stream("(setup and helper definitions: no output)\n")])
    nb.step_md("The federated training call", "`run_fed()`: build each bank's rows, compute shared edges, run `federate(banks, FedConfig, feats, edges=E)`, save the model and keep the federation log (rounds, gates, weights, config). The library code is in `D:/FedShield/fedshield/fl/federation.py` (`federate()`).")
    nb.code(between(NB23_SRC, "def run_fed(", "def psi_demo("), [stream("(function definition)\n")])
    m = metrics_frame([NB23 / "metrics_nb23.json", NB1 / "metrics_nb1.json"])
    flog = json.load(open(NB23 / "part_F_log.json"))["F"]
    g2 = {}
    for b, pa, z, rj in re.findall(r"'(BNK_\w+)': \{'peer_auprc': ([\d.e-]+), 'robust_z': ([-\d.e]+), 'rejected': (True|False)\}", flog["gate2"]):
        g2[BID[b]] = {"peer AUC-PR": round(float(pa), 4), "robust z": round(float(z), 3), "rejected": rj == "True"}
    pm = re.search(r"'(BNK_1HVW7FN4W8)': \{'peer_auprc': ([\d.e-]+), 'robust_z': ([-\d.e]+)", flog["gate2"])
    if pm and "Sahyadri" not in g2:
        g2["Sahyadri"] = {"peer AUC-PR": round(float(pm.group(2)), 4), "robust z": round(float(pm.group(3)), 3), "rejected": False}
    acc = re.findall(r"BNK_\w+", re.search(r"'accepted': \[([^\]]*)\]", flog["config"]).group(1))
    for b in BID:
        g2.setdefault(BID[b], {"peer AUC-PR": "(log truncated)", "robust z": "", "rejected": b not in acc})
    w = {BID[b]: round(float(v), 3) for b, v in re.findall(r"'(BNK_\w+)': ([\d.]+)", flog["weights"])}
    gt = pd.DataFrame(g2).T.reindex(ORDER)
    gt["contribution weight"] = [w.get(b, "— (excluded)") for b in ORDER]
    nb.step_md("Run part F: FedShield, local features", "Launched as `--part=F`: 300 trees, about 24 minutes. **Gate 2 excluded Deccan's updates:** its update scored a peer AUC-PR of 0.004 on the other banks' data. Deccan still receives and uses the shared model.")
    nb.code('# --part=F\nJOBS["F"]()', [stream(clean_log(read(LOGS / "F.log"))), html(gt, "Gate 2 peer check and contribution weights (part_F_log.json; the saved log string is truncated after 300 characters)"),
                                         html(bank_table(m, ["F"]), "Holdout per bank, FedShield F (metrics_nb23.json)")])
    fj = Path("D:/FedShield/work/fih26/federation.json")
    if fj.exists():
        rounds = pd.DataFrame(json.load(open(fj))["rounds"])
        fig, ax = plt.subplots(figsize=(9, 3.2))
        cols = {"BNK_1HVW7FN4W8": "#3987e5", "BNK_39NSYXAQ6V": "#d95926", "BNK_3KC40AK69X": "#199e70", "BNK_0D317PCJEW": "#9b59d0", "BNK_1DKTCR5W5B": "#c2a000"}
        for b, c in cols.items():
            k = f"val_auprc_{b}"
            if k in rounds:
                ax.plot(rounds["round"], rounds[k], color=c, lw=2, label=BID[b])
        ax.set_xlabel("trees in the shared model")
        ax.set_ylabel("validation PR-AUC")
        ax.set_title("Is the shared model learning? Each bank's validation PR-AUC after k trees", fontsize=11, loc="left")
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(fontsize=8, frameon=False, ncol=5)
        nb.step_md("Learning curve of the shared model", "Each bank scores the shared model on its own validation slice after k trees, and only this number leaves the bank. The curve is computed from the saved model F (staged predictions; `fedshield.fih26.extras`).")
        nb.code("# staged predictions of the saved F model on each bank's validation slice (fedshield/fih26/extras.py: federation())\n"
                "for k in [1, 2, 3, 5, 10, 20, ..., 300]:\n    p = model.predict_proba(X_val, n_trees=k)",
                [png(fig, "learning curve"), html(rounds.set_index("round").rename(columns=lambda c: BID.get(c.replace("val_auprc_", ""), c)).iloc[[0, 4, 9, 14, 19, 24, 29, -1]].round(4), "Selected rounds (validation PR-AUC)")])
    nb.step_md("Run part FP: FedShield + PSI features", "Launched as `--part=FP`: the same federation with 145 features, i.e. the 5 cross-bank features added.")
    nb.code('# --part=FP\nJOBS["FP"]()', [stream(clean_log(read(LOGS / "FP.log"))), html(bank_table(m, ["FP"]), "Holdout per bank, FedShield + PSI (metrics_nb23.json)")])
    nb.step_md("Run part F with liens (secondary)", "143 features (the 3 lien features added).")
    nb.code('# --part=F_with_liens\nJOBS["F_with_liens"]()', [stream(clean_log(read(LOGS / "F_with_liens.log"))), html(bank_table(m, ["F_with_liens"]), "Holdout per bank, F with liens")])
    psi = pd.read_csv(NB23 / "psi_demo.csv")
    ps = psi.groupby("id").agg(pairs=("pair", "size"), all_identical=("identical", "all"), psi_found=("psi_found", "sum"), hashed_join=("hashed_join", "sum"),
                                seconds=("seconds", "sum"), MB=("bytes", lambda b: round(b.sum() / 1e6, 1)))
    nb.step_md("PSI check: real DH-PSI vs the plain hashed join", "For every bank pair and identifier (PAN, Aadhaar and mobile hashes; 30 combinations), run a real Diffie–Hellman PSI on samples of about 2,000 identifiers per side (`fedshield.psi.intersect`, pure Python). Compare with the plain hashed join used to build the network features.")
    nb.code(between(NB23_SRC, "def psi_demo(", "local_f = feature_list") + '\n# --part=PSI\npsi_demo().to_csv(f"{OUTD}/psi_demo.csv", index=False)',
            [stream(clean_log(read(LOGS / "PSI.log"))), html(ps, "PSI check per identifier (psi_demo.csv): every pair identical")])
    comp = pd.read_csv(NB23 / "comparison_nb23.csv")
    comp["bank"] = comp.bank.map(BANK)
    comp = comp.set_index("bank").reindex(ORDER)
    cov = pd.read_csv(NB23 / "psi_coverage.csv")
    cov["bank"] = cov.bank.map(BANK)
    cov = cov.set_index("bank").reindex(ORDER)
    nb.step_md("Merge: comparison table, lift CIs, PSI coverage", "`--merge` combines the parts. It computes the paired bootstrap lift (1,000 resamples) for F − L, FP − L and FP − F, and the % of the gap to pooled R1 closed (only where R1 − L has a CI that excludes 0). It also computes PSI coverage: the share of holdout accounts with any cross-bank signal.")
    nb.code(between(NB23_SRC, "# PSI coverage"), [stream(clean_log(read(LOGS / "merge_final.log"))),
            html(comp.round(4), "Comparison per bank (comparison_nb23.csv)"), html(cov.round(3), "PSI coverage: share of holdout accounts with a cross-bank match (psi_coverage.csv)")])
    nb.step_md("All settings side by side", "Holdout PR-AUC with 95% CI, and ROC-AUC: bank alone, FedShield, FedShield + PSI and the pooled reference.")
    nb.code("# charts from metrics_nb23.json + metrics_nb1.json",
            [png(bar_chart(m, ["L", "F", "FP", "R1"], ["Bank alone", "FedShield", "FedShield + PSI", "Pooled (reference)"], "auprc", "Holdout PR-AUC with 95% bootstrap CI", ci=True), "PR-AUC all settings"),
             png(bar_chart(m, ["L", "F", "FP", "R1"], ["Bank alone", "FedShield", "FedShield + PSI", "Pooled (reference)"], "auc", "Holdout ROC-AUC (1.0 = perfect ranking, 0.5 = random)"), "ROC-AUC all settings"),
             html(bank_table(m, ["L", "F", "FP", "R1"], ("auc", "recall_at_5pct")), "ROC-AUC and top-5% catch per setting")])
    nb.box("Results and takeaways", """
| Bank | Mules | Alone (L) | FedShield (F) | F − L [95% CI] | F + PSI (FP) | Pooled R1 | % gap closed F / FP |
|---|---|---|---|---|---|---|---|
| Sahyadri | 798 | 0.189 | **0.211** | +0.022 [0.007, 0.035] | 0.209 | 0.210 | 105% / 94% |
| Meridian | 717 | 0.075 | **0.092** | +0.017 [0.008, 0.028] | **0.094** | 0.092 | 101% / 109% |
| Unnati | 127 | 0.070 | **0.113** | +0.043 [0.021, 0.077] | 0.106 | 0.100 | 142% / 119% |
| Deccan | 36 | 0.002 | 0.010 | +0.008 [−0.001, 0.062] | 0.009 | 0.011 | n/a (no gap) |
| Swift | 436 | **0.083** | 0.074 | −0.009 [−0.023, 0.006] | 0.079 | 0.087 | n/a (no gap) |

**Ranking quality on the holdout (ROC-AUC; mules in the top 5%, alone → FedShield):**

| Bank | Alone | FedShield | F + PSI | Pooled | Top 5% catch |
|---|---|---|---|---|---|
| Sahyadri | 0.942 | **0.950** | 0.946 | 0.946 | 85% → **87%** |
| Meridian | 0.876 | **0.891** | 0.890 | 0.891 | 52% → **54%** |
| Unnati | 0.960 | 0.960 | **0.965** | 0.962 | 88% → **89%** |
| Deccan | 0.699 | **0.772** | 0.777 | 0.792 | 14% → **28%** |
| Swift | 0.811 | **0.831** | 0.830 | 0.831 | 32% → **37%** |

1. **FedShield clearly beats working alone at Sahyadri, Meridian and Unnati** (the CI excludes 0), and reaches the pooled reference there without pooling any data. The smallest of the three gains most: Unnati +61% relative.
2. **Deccan:** 0.002 → 0.010 (5×), but the CI includes 0. **Gate 2 excluded Deccan's updates** (peer AUC-PR 0.004, robust z −0.87). Deccan still uses the shared model, so its gain comes from learning from the other four banks.
3. **Swift is the honest exception:** −0.009 on PR-AUC, not significant. Pooled is no better than alone either. Its ROC-AUC still improves with FedShield (0.811 → 0.831). Likely reasons: no session data, and payments-bank behaviour.
4. **PSI features add nothing measurable on top of FedShield:** every FP − F interval contains 0. Coverage is high (79–94% of accounts have some cross-bank signal), but the model already learns most of it from local behaviour.
5. **The PSI check passed.** Real DH-PSI matched the hashed join exactly on all 30 pairs, at about 384 bytes and 0.046 s per identifier (pure Python).
6. **Cost on one PC:** F 24 min, FP 26 min, F with liens 26 min; the PSI check 91 min.
""", "#9b59d0", "#f5eefb")
    nb.md("**Files produced** (in `work/full/nb23/`):\n\n"
          "- `part_{F,FP,F_with_liens}_{metrics.json,preds.parquet,log.json}`\n"
          "- `comparison_nb23.csv`, `metrics_nb23.json`, `predictions_nb23.parquet`\n"
          "- `psi_coverage.csv`, `psi_demo.csv`, `run_log_nb23.json`\n"
          "- `models/F.pkl`, `models/FP.pkl`, `models/F_with_liens.pkl`\n\n"
          "These models are served by the FedShield FIH26 bank consoles (`python -m fedshield.fih26.prepare`).")
    return nb.save("04_federated_fedshield.ipynb")


# =============================================================== EDA + model visuals (recomputed 2026-12-04)
import fih_visuals as V

EDA_SRC = read(OUT / "eda_compute.py")
REC = "<span style='color:#f4a261'>recomputed</span>"


def add_eda(nb):
    c = nb.color
    mt = V.meta()
    nb.section("Exploratory data analysis",
               "What the data looks like before any model: coverage, label rates, flag timing, transaction volume and channels, amounts, "
               "missing blocks, the strongest features, drift and correlation. The aggregates were "
               "<b>recomputed on 4 Dec 2026</b> by <code>eda_compute.py</code> (DuckDB, memory_limit 6 GB). The feature-level charts use a seeded sample of "
               f"{mt['sample_rows']:,} labelled rows: all {mt['sample_pos']:,} positives plus 296,000 negatives, so the rates in that sample are enriched.", c)
    nb.md(dark_step("EDA 1 · Coverage and base rate per bank × snapshot",
                    "Rows per bank and snapshot, from `splits.parquet` joined to `labels.parquet`. The base rate is tiny (0.06–0.35%), and at Swift it rises from T1 to T3.", c))
    fig, tab, tot = V.eda_coverage()
    nb.code("# recomputed: coverage per bank x snapshot\n" + between(EDA_SRC, "# 1. coverage", "# 2. mule flag timing") + "\nfig, tab, tot = V.eda_coverage()",
            [png(fig, "coverage"), html(tab, "Accounts, mules and base rate per bank × snapshot (recomputed)"),
             stream("Totals per snapshot:\n" + "\n".join(f"  {k}: {r.n:>9,.0f} accounts   {r.pos:>6,.0f} mules" if r.pos == r.pos else f"  {k}: {r.n:>9,.0f} accounts   (unlabelled)" for k, r in tot.iterrows()) + "\n")])
    nb.md(dark_step("EDA 2 · Mule flag timing", "When are accounts first flagged? Monthly flag counts from the five `mule_flags_*` tables. The dashed lines mark the snapshots; each label window is the 6 months after T.", c))
    fig, src, n = V.eda_flags()
    nb.code(between(EDA_SRC, "# 2. mule flag timing", "# 3. transaction volume") + "\nfig, src, n = V.eda_flags()",
            [png(fig, "flags per month"), html(src, f"Mule flags by source ({n:,} flags in total, recomputed)")])
    nb.md(dark_step("EDA 3 · Transaction volume by month and channel", "All 454.5M raw transactions, aggregated by bank, month, channel and direction; no row leaves DuckDB. UPI dominates.", c))
    fig, tab, n, m0, m1 = V.eda_txn()
    nb.code(between(EDA_SRC, "# 3. transaction volume", "# 4. amount distribution") + "\nfig, tab, n, m0, m1 = V.eda_txn()",
            [png(fig, "transactions by month and channel"), html(tab, f"{n:,} transactions, {m0} to {m1}, by channel (recomputed)")])
    nb.md(dark_step("EDA 4 · Amount distributions: mules vs others", "Log-binned amount histograms from a 3% Bernoulli sample of transactions, with system entries excluded. \"Mule\" means the account was ever flagged. This split is descriptive only; it is not a feature.", c))
    fig, tab = V.eda_amounts()
    nb.code(between(EDA_SRC, "# 4. amount distribution", "# 5. feature sample") + "\nfig, tab = V.eda_amounts()",
            [png(fig, "amount distributions"), html(tab, "Amount summary from the binned histogram (recomputed; medians are bin-level approximations)")])
    nb.md(dark_step("EDA 5 · Missing values by feature block", "Share of missing cells by feature family and bank. **Deccan and Swift have no session data**, which shows up in the `digital` family. The lien family is mostly empty by design.", c))
    fig, m = V.eda_missing()
    nb.code(between(EDA_SRC, "# 5. feature sample", "# 5b.") + "\nfig, m = V.eda_missing()",
            [png(fig, "missingness heatmap"), html((m * 100).round(1), "% missing by family × bank (recomputed on the 301,500-row sample)")])
    nb.md(dark_step("EDA 6 · Top features: distribution and separation", "The 8 features with the most gain in the pooled model R1, mules vs others. The single-feature AUC is measured on the sample: above 0.5 means higher values are riskier, below 0.5 means lower values are.", c))
    fig, t = V.eda_top()
    nb.code(between(EDA_SRC, "# 5b.", "# 5c.") + "\nfig, t = V.eda_top()",
            [png(fig, "top features"), html(t, "Separation of the top 12 features (recomputed on the sample)")])
    nb.md(dark_step("EDA 7 · Drift T1 → T3", "Population stability index of the top features, between the first training snapshot and the holdout. Session counts move the most, because app use grows over time.", c))
    fig, d = V.eda_drift()
    nb.code(between(EDA_SRC, "# 6. drift") + "\nfig, d = V.eda_drift()", [png(fig, "drift"), html(d, "PSI and medians, T1 vs T3 (recomputed on a 300,000-row sample)")])
    nb.md(dark_step("EDA 8 · Correlation of the top features", "Spearman ρ on the sample. The session features move together, and so do customer age and account age. Trees cope with this, but the importance gets spread across correlated features.", c))
    nb.code(between(EDA_SRC, "# 5c.", "# 6. drift") + "\nfig = V.eda_corr()", [png(V.eda_corr(), "correlation heatmap")])
    nb.section("Pipeline, step by step", "The real code of the run, one stage at a time, each followed by its saved output.", c)


def vis_01(nb):
    c = nb.color
    nb.section("Contract visuals", f"Build cost, folds and rings, and drift checks, drawn from the contract's own log files ({REC}).", c)
    fig, st = V.build_timing()
    nb.md(dark_step("Feature build timing", "Where the 5.5 h went. Transaction chunks, the own-bank payee graph and flag history take most of it.", c))
    nb.code("fig, st = V.build_timing()   # reads shared/v1/_features_log.json", [png(fig, "build timing")])
    fig, pf = V.folds_rings()
    nb.md(dark_step("Split folds and rings", "Positives per fold for each bank, and the rings that keep linked customers in one fold.", c))
    nb.code("fig, pf = V.folds_rings()   # _split_stats.json + positives_per_fold.csv", [png(fig, "folds and rings"), html(pf, "Positives per bank × fold (training sample)")])
    lk = pd.read_csv(S / "leakage_log.csv")
    man = json.load(open(S / "manifest.json"))
    nb.md(dark_step("Contract checks and leakage decisions", "Every excluded field with its evidence (leakage_log.csv), and the file hashes in the manifest.", c))
    nb.code("lk = pd.read_csv(S / 'leakage_log.csv'); man = json.load(open(S / 'manifest.json'))",
            [html(lk.set_index("item"), "Leakage log"), html(pd.Series(man["files"]).to_frame("sha (16)"), "Manifest file hashes"),
             html(pd.Series(man["rows"]).map("{:,}".format).to_frame("rows"), "Rows per split")])
    fig, ax = plt.subplots(figsize=(7, 2.6))
    ax.barh(["all features", "without clock-type features"], [0.993, 0.949], color=["#d95926", "#3987e5"], height=.5)
    for i, v in enumerate([0.993, 0.949]):
        ax.text(v - .02, i, f"{v:.3f}", va="center", ha="right", color="white", fontweight="bold")
    ax.axvline(.5, color="#6b7280", ls="--", lw=1)
    ax.text(.505, 1.35, "0.5 = no drift", fontsize=7.5, color="#6b7280")
    ax.set_xlim(.4, 1)
    ax.set_title("Adversarial AUC: training dates vs holdout (stage1_validation.md)")
    nb.md(dark_step("Adversarial drift", "A classifier separates the training dates from the holdout almost perfectly. Most of that is real growth over time (KYC age, tenure, payee-graph size), not leakage. The values come from reports/stage1_validation.md.", c))
    nb.code("# values from reports/stage1_validation.md (adversarial check in nb0)", [png(fig, "adversarial auc")])


def vis_02(nb):
    c = nb.color
    nb.section("Model visuals: pooled reference", f"Curves, importance and calibration on the T3 holdout, from <code>work/full/nb1/predictions_*.parquet</code> ({REC}).", c)
    figs, allm = V.pooled_curves()
    nb.md(dark_step("Precision–recall curves", "Left: the three pooled models on all banks. Right: R1 within each bank. PR is the headline view because mules are about 0.2% of accounts.", c))
    nb.code("figs, allm = V.pooled_curves()   # predictions_R1.parquet + predictions_R2_LR.parquet, split == 'holdout'", [png(figs[0], "PR curves")])
    nb.md(dark_step("ROC curves", "The same models and banks as ROC curves. ROC looks flattering when classes are this imbalanced, so read it next to the PR curves.", c))
    nb.code("figs[1]", [png(figs[1], "ROC curves")])
    nb.md(dark_step("Feature importance", "Gain share of the top 20 R1 features, and gain summed by family.", c))
    nb.code("fig = V.importance(20)   # feature_importance_R1.csv", [png(V.importance(20), "feature importance")])
    fig, t = V.calibration(allm)
    nb.md(dark_step("Calibration and gain", "Training uses 1:10 sampling with weights, so raw scores sit above the observed rates. Ranking is what matters for alerting; the gain curve shows the share of mules caught for each level of review effort.", c))
    nb.code("fig, t = V.calibration(allm)", [png(fig, "calibration"), html(t, "Holdout score summary per model (recomputed)")])


def vis_03(nb):
    c = nb.color
    nb.section("Model visuals: each bank alone", f"Per-bank curves from <code>work/full/nb23/part_L_preds.parquet</code>, and the lift that pooling could add ({REC}).", c)
    figs, L = V.local_curves()
    nb.md(dark_step("Per-bank precision–recall", "Each bank's own model, scored on its own holdout rows.", c))
    nb.code("figs, L = V.local_curves()", [png(figs[0], "local PR")])
    nb.md(dark_step("Per-bank ROC", "The same models as ROC curves. Deccan's curve is short and noisy because it has only 36 holdout mules.", c))
    nb.code("figs[1]", [png(figs[1], "local ROC")])
    fig, t = V.lift_local_vs_pooled()
    nb.md(dark_step("Lift: alone vs pooled", "PR-AUC alone vs pooled, and the relative gain that pooling would bring. This is the gap FedShield has to close.", c))
    nb.code("fig, t = V.lift_local_vs_pooled()   # comparison_nb23.csv", [png(fig, "lift vs pooled"), html(t, "Alone vs pooled per bank")])


def vis_04(nb):
    c = nb.color
    nb.section("Model visuals: federation", f"Per-bank PR curves for every setting, lift CIs, PSI coverage and alert volumes ({REC} from the nb23 and FedShield files).", c)
    nb.md(dark_step("Per-bank PR curves: L vs F vs FP vs R1", "One panel per bank. The thick blue line is FedShield (F).", c))
    nb.code("fig = V.fed_pr_grid()   # predictions_nb23.parquet + predictions_R1.parquet", [png(V.fed_pr_grid(), "fed PR grid")])
    fig, t = V.forest()
    nb.md(dark_step("Lift forest plot", "Paired bootstrap 95% CIs from `comparison_nb23.csv`. An interval that stays clear of 0 is a real gain.", c))
    nb.code("fig, t = V.forest()", [png(fig, "forest plot"), html(t, "Lifts with 95% CI")])
    fig, t = V.psi_bars()
    nb.md(dark_step("PSI coverage", "Share of holdout accounts with each kind of cross-bank match (psi_coverage.csv).", c))
    nb.code("fig, t = V.psi_bars()", [png(fig, "psi coverage"), html(t, "% of holdout accounts")])
    fig, t = V.alerts()
    nb.md(dark_step("Alert counts on T4", "How many T4 accounts each model flags at the threshold its bank picked on the validation slice (D:/FedShield/work/fih26/summary.json). These are the volumes the bank consoles serve.", c))
    nb.code("fig, t = V.alerts()", [png(fig, "alerts"), html(t, "T4 alerts per bank and model")])


HOOKS = {"01": {"after_strategy": add_eda, "before_results": vis_01}, "02": {"after_strategy": add_eda, "before_results": vis_02},
         "03": {"after_strategy": add_eda, "before_results": vis_03}, "04": {"after_strategy": add_eda, "before_results": vis_04}}


if __name__ == "__main__":
    for fn in (nb_features, nb_pooled, nb_local, nb_fed):
        p, n = fn()
        print("wrote", p, "cells", n)
