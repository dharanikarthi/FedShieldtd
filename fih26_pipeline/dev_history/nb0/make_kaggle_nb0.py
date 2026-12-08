"""Generate analysis/nb0_data_and_features_kaggle.ipynb (self-contained; scripts embedded with %%writefile)."""
import json
B = "D:/datasets/analysis/nb0/"
FIND_OLD_1 = 'def find(part, local):\n    return [p for p in glob.glob("/kaggle/input/*") if part in p][0] if KAGGLE else f"{ROOT}/{local}"'
FIND_OLD_2 = '''def find(slug_part, local):
    if KAGGLE:
        c = [p for p in glob.glob("/kaggle/input/*") if slug_part in p]
        return c[0]
    return f"{ROOT}/{local}"'''
FIND_NEW = '''def find(part, local):
    env = os.environ.get("FIH_" + part.split("-")[0].upper())     # FIH_D1 / FIH_D3 / FIH_D4 / FIH_D5 set by the notebook
    if env: return env
    if KAGGLE:
        c = [p for p in glob.glob("/kaggle/input/*") + glob.glob("/kaggle/input/*/*") + glob.glob("/kaggle/input/*/*/*") if part in p and os.path.isdir(p)]
        return c[0]
    return f"{ROOT}/{local}"'''
def src(name):
    s = open(B + name, encoding="utf-8").read()
    s = s.replace(FIND_OLD_1, FIND_NEW).replace(FIND_OLD_2, FIND_NEW)
    return s
cells = []
def md(t): cells.append({"cell_type": "markdown", "metadata": {}, "source": t})
def code(t): cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": t})
CSS = "<div style='border-left:6px solid {c};background:{bg};padding:10px 14px;border-radius:6px;margin:6px 0'>{t}</div>"
def box(t, kind="info"):
    c, bg = {"info": ("#2b6cb0", "#ebf4ff"), "warn": ("#c05621", "#fffaf0"), "ok": ("#2f855a", "#f0fff4")}[kind]
    return CSS.format(c=c, bg=bg, t=t)

md("""<h1 style='color:#1a365d'>NB0: Data &amp; Features (FIH26 mule detection with FedShield)</h1>
<p><b>Goal in one line:</b> turn the raw banking data into one clean table: one row per account per date, with
"behaviour so far" columns and a label saying whether the account was flagged as a <b>money mule</b> in the next 6 months.</p>
""" + box("<b>How to run</b><ol>"
          "<li>Settings: <b>CPU</b> (no GPU). <b>Attach the datasets</b> with <i>Add Input</i> (D5 + D4 for the quick test; D1 + D3 + D4 for full). "
          "Kaggle does not let a <i>Save &amp; Run All</i> (background) run attach new datasets via <code>kagglehub</code>, so attaching them first is required.</li>"
          "<li><b>First run a quick test:</b> leave <code>QUICK_TEST = True</code> in the next code cell → uses the small D5 sample (~10 min).</li>"
          "<li>If it ends with <b>CONTRACT OK</b>, set <code>QUICK_TEST = False</code> and <i>Run All</i> again → full data (~1.5–2 h).</li>"
          "<li>Download the zip shown in the last cell (<code>/kaggle/working/nb0_v1_full.zip</code> or <code>nb0_v1_quicktest.zip</code>) and unzip it into "
          "<code>D:\\datasets\\kaggle_outputs\\nb0\\</code>.</li></ol>") + """
<details><summary><b>Plain-language glossary</b></summary><ul>
<li><b>Mule account</b>: an account used to receive and pass on stolen money.</li>
<li><b>Snapshot date T</b>: the "as of" date. Features only look at data <i>before</i> T; the label looks at the 6 months <i>after</i> T.</li>
<li><b>Leakage</b>: a column that secretly contains the answer (for example "account frozen"). We never use those.</li>
<li><b>Fold</b>: one of 5 equal slices used to test a model on data it did not train on. Linked customers always share a fold.</li>
</ul></details>""")

code("""# ============ CONFIG: the only cell you need to edit ============
QUICK_TEST = True          # True  = quick test on the D5 sample (~10 min)
                           # False = FULL run on D1 + D3 + D4 (~1.5-2 h)
SEED = 42
FEATURE_VERSION = 'v1'
# ================================================================
import os, sys, glob, time, json, subprocess, shutil
WORK = '/kaggle/working'; os.makedirs(f'{WORK}/nb0', exist_ok=True); os.makedirs(f'{WORK}/tmp', exist_ok=True)
T_START = time.time()
print('Mode:', 'QUICK TEST (D5 sample)' if QUICK_TEST else 'FULL (D1 + D3 + D4)')""")

md("<h2>Step 0 · Get the data</h2>" + box(
    "We look for each dataset in <code>/kaggle/input</code> (if you attached it). If it is not there, we download it with "
    "<code>kagglehub</code> (needs internet ON). The raw per-bank exports D2-A…E are <b>not</b> needed: D1 already contains the same "
    "transactions in one common format."))
code("""DATASETS = {   # slug on Kaggle -> environment variable the scripts read
    'rupeshrbih/fih26-d1-core-banking':      'FIH_D1',
    'rupeshrbih/fih26-d3-digital-context':   'FIH_D3',
    'rupeshrbih/fih26-d4-lending-deposits':  'FIH_D4',
    'rupeshrbih/fih26-d5-lite-sample':       'FIH_D5',
}
# Not used (raw duplicates of D1): fih26-d2a-raw-bank-a ... fih26-d2e-raw-bank-e
NEEDED = ['FIH_D5', 'FIH_D4'] if QUICK_TEST else ['FIH_D1', 'FIH_D3', 'FIH_D4']

def locate(slug):
    name = slug.split('/')[1]
    hits = [p for d in range(1, 6) for p in glob.glob('/kaggle/input' + '/*' * d)
            if os.path.basename(p.rstrip('/')) == name and os.path.isdir(p)]
    if hits:
        return hits[0], 'attached'
    import kagglehub
    try:
        return kagglehub.dataset_download(slug), 'downloaded'
    except Exception as e:
        raise RuntimeError(
            f'Dataset {slug} is not attached, and Kaggle refused to download it in this session ({e}). '
            'Fix: in the notebook editor click "Add Input", search the dataset name, add it '
            '(D5 + D4 for QUICK_TEST, D1 + D3 + D4 for full), then Save & Run All again.') from None

for slug, env in DATASETS.items():
    if env not in NEEDED: continue
    path, how = locate(slug)
    # kagglehub returns a version folder; the data sits directly inside it
    os.environ[env] = path
    print(f'{env:7s} {how:10s} {path}  ->', sorted(os.listdir(path))[:6])

for lib in ['duckdb', 'pyarrow', 'pandas', 'sklearn', 'lightgbm']:
    try: __import__(lib); print(lib, 'ok')
    except ImportError:
        print(lib, 'MISSING -> installing'); subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', lib if lib != 'sklearn' else 'scikit-learn'])""")

for name, title, expl in [
    ("nb0_splits.py", "Code file 1/3 · snapshots, labels, grouping",
     "Writes the script that builds the account list per date, the 6-month mule label and the 'ring' groups (customers linked by a shared PAN, Aadhaar, mobile or device)."),
    ("nb0_features.py", "Code file 2/3 · features",
     "Writes the script that computes about 150 behaviour columns, each using only data from the 30/90/180 days <b>before</b> the date T."),
    ("nb0_contract.py", "Code file 3/3 · contract and checks",
     "Writes the script that saves the shared files and runs 11 safety checks (no label inside the features, no customer split across banks, every bank has mules in every fold, ...).")]:
    md(f"<h3>{title}</h3>" + box(expl) + "<p><i>This cell only saves a file; nothing runs yet.</i></p>")
    code(f"%%writefile /kaggle/working/nb0/{name}\n" + src(name))

def run_cell(script, full_flag=True):
    return ("args = [sys.executable, '-I', f'{WORK}/nb0/" + script + "'] + ([] if QUICK_TEST else ['--full'])\n"
            "t = time.time(); r = subprocess.run(args, capture_output=True, text=True)\n"
            "print(r.stdout[-5000:]); print(r.stderr[-3000:]) if r.returncode else None\n"
            "print(f'--- {round(time.time()-t)} s, exit code {r.returncode}'); assert r.returncode == 0, 'step failed: read the error above'")

md("<h2>Step 1 · Snapshots and labels</h2>" + box(
    "Four dates: <b>T1 = 30 Sep 2024</b> and <b>T2 = 31 Dec 2024</b> (training), <b>T3 = 30 Jun 2025</b> (holdout, used once for the final score), "
    "<b>T4 = 31 Dec 2025</b> (test, no labels). For each date we keep accounts that were open and not yet flagged, and label them 1 if they were "
    "flagged as a mule in the next 6 months.") + box("Accounts already flagged before T are removed: you cannot 'predict' a mule that is already caught.", "warn"))
code(run_cell("nb0_splits.py"))
md("<h2>Step 2 · Folds and the validation slice</h2>" + box(
    "Each ring of linked customers is put in one of 5 folds and keeps it on both training dates. Fold 4 is the <b>validation slice</b> every model "
    "(pooled, local, federated) uses to pick its alert threshold."))
code("""import pandas as pd, numpy as np
OUT = f'{WORK}/shared/v1'
e = pd.read_parquet(f'{OUT}/_ent_candidates.parquet')
e['fold'] = e['fold_ring_id'].astype(int); e['group_id'] = e['ring_id']
e['is_val'] = (e.role == 'train') & (e.fold == 4); e['is_holdout'] = e.role == 'holdout'; e['is_test'] = e.role == 'test'
tc = set(e[e.role == 'train'].customer_id); e['new_cust_after_T2'] = e.is_holdout & ~e.customer_id.isin(tc)
e[['account_id','customer_id','group_id','bank_id','snap','T','fold','is_val','is_holdout','is_test','new_cust_after_T2']].to_parquet(f'{OUT}/splits.parquet', index=False)
e[['account_id','snap','y','flag_date']].to_parquet(f'{OUT}/_labels_raw.parquet', index=False)
from IPython.display import HTML, display
t = e[e.role != 'test'].groupby(['snap','bank_id']).y.agg(accounts='size', mules='sum').reset_index()
display(HTML('<b>Accounts and mules per date and bank</b>' + t.to_html(index=False)))""")
md("<h2>Step 3 · Features (the long step)</h2>" + box(
    "Behaviour in the 30/90/180 days before T: money in and out, how fast money passes through, number of counterparties, round or "
    "just-under-limit amounts, night and weekend activity, app sessions and devices, earlier alerts, products held, and more.") +
   box("<b>Never used</b> (they reveal the answer): account status, lien amount on the snapshot, closure date, the negative registry, alert outcomes.", "warn"))
code(run_cell("nb0_features.py"))
md("<h2>Step 4 · Feature dictionary and logs</h2>" + box("Copies the reviewed feature dictionary (family, typology, local or cross-bank scope, headline flag) and the leakage log from the dev run."))
code("open(f'{WORK}/shared/v1/feature_dict.csv','w').write(" + json.dumps(open("D:/datasets/work/dev/shared/v1/feature_dict.csv", encoding="utf-8").read()) + ")\n"
     "open(f'{WORK}/shared/v1/leakage_log.csv','w').write(" + json.dumps(open("D:/datasets/work/dev/shared/v1/leakage_log.csv", encoding="utf-8").read()) + ")\n"
     "open(f'{WORK}/shared/v1/data_card.md','w').write(" + json.dumps(open("D:/datasets/work/dev/shared/v1/data_card.md", encoding="utf-8").read()) + ")\n"
     "print('copied')")
md("<h2>Step 5 · Contract files and safety checks</h2>" + box("If any check fails, the notebook stops here with the name of the failed check.", "warn"))
code(run_cell("nb0_contract.py") + """
m = json.load(open(f'{WORK}/shared/v1/manifest.json'))
display(HTML('<b>Checks</b>' + pd.Series(m['checks']).to_frame('passed').to_html()))
display(HTML(f"<b>Rows</b>: {m['rows']}<br><b>Adversarial AUC</b> (train dates vs holdout): {m['adversarial'].get('auc')}"))""")
md("<h2>Step 6 · Save everything as one zip</h2>" + box("Download the zip from the right-hand <b>Output</b> panel (or the link below) and unzip it into <code>D:\\datasets\\kaggle_outputs\\nb0\\</code>.", "ok"))
code("""for p in ['_ent_candidates.parquet', 'features_raw.parquet']:
    fp = f'{WORK}/shared/v1/{p}'
    if os.path.exists(fp): os.remove(fp)
name = 'nb0_v1_quicktest' if QUICK_TEST else 'nb0_v1_full'
zp = shutil.make_archive(f'{WORK}/{name}', 'zip', f'{WORK}/shared')
shutil.rmtree(f'{WORK}/tmp', ignore_errors=True)
print(zp, round(os.path.getsize(zp)/1e6, 1), 'MB | total runtime', round((time.time()-T_START)/60, 1), 'min')
from IPython.display import FileLink; display(FileLink(os.path.basename(zp)))""")
nb = {"cells": cells, "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}}, "nbformat": 4, "nbformat_minor": 5}
json.dump(nb, open("D:/datasets/analysis/nb0_data_and_features_kaggle.ipynb", "w", encoding="utf-8"), indent=1)
print("written", len(cells), "cells")
