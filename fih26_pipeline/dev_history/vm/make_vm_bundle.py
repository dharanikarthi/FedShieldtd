"""Build the VM bundle zip (derived contract + code + PSI id hashes; no raw transactions). Run after the full contract passes.
python -I make_vm_bundle.py  ->  D:/datasets/work/fih26_vm_bundle.zip"""
import os, zipfile, glob
import duckdb
R = "D:/datasets"; S = f"{R}/work/full/shared/v1"; Z = f"{R}/work/fih26_vm_bundle.zip"
SKIP = ("_ckpt", "features_raw.parquet", "_ent_candidates.parquet", "_labels_raw.parquet")
# PSI demo input: only bank_id + the three identifier hashes (already hashed in the data)
psi = f"{R}/work/full/psi_ids.parquet"
duckdb.sql(f"copy (select bank_id, pan_hash, aadhaar_hash, mobile_hash from '{R}/archive (8)/customers/customers.parquet') to '{psi}' (format parquet)")
z = zipfile.ZipFile(Z, "w", zipfile.ZIP_DEFLATED, compresslevel=1)
def add(src, arc): z.write(src, arc)
for f in os.listdir(S):
    if f not in SKIP and not f.startswith("_ckpt"): add(f"{S}/{f}", f"work/full/shared/v1/{f}")
for f in ["fs_common.py", "nb1/nb1_r1.py", "nb1/nb1_r2_lr.py", "nb23/nb23_local_fed.py"]:
    add(f"{R}/analysis/{f}", f"analysis/{f}")
add(f"{R}/analysis/vm/run_vm.sh", "run_vm.sh")
add(f"{R}/project/fedshield_config.yaml", "project/fedshield_config.yaml")
add(psi, "psi_ids.parquet")
for p in glob.glob("D:/FedShield/fedshield/**/*.py", recursive=True):
    add(p, "FedShield/" + os.path.relpath(p, "D:/FedShield").replace("\\", "/"))
z.close(); print(Z, round(os.path.getsize(Z) / 1e6), "MB")
