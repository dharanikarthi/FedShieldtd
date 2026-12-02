"""Add descriptions/formulas (fedshield/fstore/describe.py) to results/feature_catalogue.json
without rebuilding the store (which needs the raw data)."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fedshield.fstore.describe import enrich  # noqa: E402

p = ROOT / "results" / "feature_catalogue.json"
c = json.loads(p.read_text(encoding="utf-8"))
for k, d in c["datasets"].items():
    rows = d["features"]
    n = enrich(rows, k)
    miss = [r["name"] for r in rows if not r.get("about")]
    nof = [r["name"] for r in rows if not r.get("formula")]
    print(f"{k}: {len(rows)} features, {n} described, missing about: {miss}, missing formula: {nof}")
p.write_text(json.dumps(c, ensure_ascii=False), encoding="utf-8")
