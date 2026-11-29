"""Offline and online stores, one per member bank.

Offline   work/fstore/<dataset>/<bank>/v<version>.parquet, keyed (account, as_of), plus a manifest
          (definition hash, row count, compute time, contract checks). Used for training.
Online    the latest value per account, updated event by event (count / sum / share / max / min /
          rolling-window peaks). Used for live scoring. `parity()` replays events through the online
          updater and compares with the offline values, so training and serving cannot drift apart.
"""
import hashlib
import json
import time
from collections import defaultdict, deque
from datetime import timedelta

import numpy as np
import pandas as pd

from fedshield.config import WORK
from fedshield.fstore.specs import FEATURES

ROOT = WORK / "fstore"


def version(features):
    blob = json.dumps([f.to_dict() for f in features], sort_keys=True).encode()
    return hashlib.sha256(blob).hexdigest()[:10]


def write_offline(dataset, bank, df, features, as_of, seconds, checks):
    v = version(features)
    d = ROOT / dataset / bank
    d.mkdir(parents=True, exist_ok=True)
    df = df.assign(as_of=as_of or "full window")
    df.to_parquet(d / f"v{v}.parquet", index=False)
    man = {"dataset": dataset, "bank": bank, "version": v, "rows": int(len(df)), "features": [f.name for f in features],
           "as_of": as_of or "full window", "computed_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "seconds": round(seconds, 1),
           "checks": checks}
    (d / f"v{v}.json").write_text(json.dumps(man, indent=1))
    return man


def contract_checks(df, features, contract):
    """Range and missing-rate checks against the shared contract; returns per-feature pass/fail."""
    spec = {c["name"]: c for c in contract.get("features", [])}
    out = {}
    for f in features:
        if f.name not in df or f.name not in spec:
            continue
        c, x = spec[f.name], pd.to_numeric(df[f.name], errors="coerce")
        lo, hi = c.get("valid_range", [None, None])
        miss = float(x.isna().mean())
        inr = float(((x >= lo) & (x <= hi)).mean()) if lo is not None and x.notna().any() else 1.0
        out[f.name] = {"missing": round(miss, 4), "expected_missing": c.get("expected_missing"),
                       "in_range": round(inr, 4), "pass": inr >= 0.99 and miss <= (c.get("expected_missing") or 0) + 0.05}
    return out


class OnlineStore:
    """Incremental per-account state. Supports the aggregate kinds that are exactly updatable
    (count, sum, mean, share, max, min, count_distinct) and rolling-window peaks."""

    def __init__(self, features):
        self.fs = [f for f in features if (f.kind == "aggregate" and f.agg not in ("median", "std")) or f.kind in ("peak", "derived")]
        self.state = defaultdict(lambda: {"n": defaultdict(float), "s": defaultdict(float), "mx": {}, "mn": {},
                                          "set": defaultdict(set), "win": defaultdict(deque), "wsum": defaultdict(float),
                                          "peak": defaultdict(float)})

    @staticmethod
    def _pred(where, e):
        if not where:
            return True
        hour, dow, dom = e["ts"].hour, (e["ts"].weekday() + 1) % 7, e["ts"].day
        env = {"is_credit": bool(e["is_credit"]), "amt": e["amt"], "amount": e["amount"], "channel": e["channel"],
               "channel_group": e["channel_group"], "is_atm": bool(e["is_atm"]), "balance": e["balance"],
               "hour_ts": hour, "dow": dow, "dom": dom}
        py = (where.replace("NOT ", "not ").replace(" AND ", " and ").replace(" OR ", " or ").replace(" IN ", " in ")
              .replace("hour(ts)", "hour_ts").replace("dayofweek(ts)", "dow").replace("day(ts)", "dom")
              .replace("abs(balance)", "abs(balance)").replace(" = ", " == ").replace("%", "%"))
        try:
            return bool(eval(py, {"abs": abs}, env))
        except TypeError:
            return False

    def update(self, e):
        st = self.state[e["account"]]
        for f in self.fs:
            k = f.name
            if f.kind == "aggregate":
                hit = self._pred(f.where, e)
                v = e.get(f.value or "amt")
                if f.agg == "count":
                    st["n"][k] += hit
                elif f.agg == "sum":
                    st["s"][k] += v if hit else 0.0
                elif f.agg == "mean":
                    if hit and v is not None:
                        st["s"][k] += v; st["n"][k] += 1
                elif f.agg == "share":
                    st["s"][k] += hit; st["n"][k] += 1
                elif f.agg == "share_known":
                    if v is not None and not (isinstance(v, float) and np.isnan(v)):
                        st["s"][k] += hit; st["n"][k] += 1
                elif f.agg in ("max", "min"):
                    if hit and v is not None and not (isinstance(v, float) and np.isnan(v)):
                        d = st["mx"] if f.agg == "max" else st["mn"]
                        d[k] = v if k not in d else (max(d[k], v) if f.agg == "max" else min(d[k], v))
                elif f.agg == "count_distinct":
                    if hit and v is not None:
                        st["set"][k].add(v)
            elif f.kind == "peak":
                n, unit = f.window.split()
                span = timedelta(**{{"HOUR": "hours", "DAY": "days"}[unit]: int(n)})
                q = st["win"][k]
                x = (1.0 if f.agg == "count" else e[f.value]) if self._pred(f.where, e) else 0.0
                q.append((e["ts"], x)); st["wsum"][k] += x
                while q and q[0][0] < e["ts"] - span:
                    st["wsum"][k] -= q.popleft()[1]
                st["peak"][k] = max(st["peak"][k], st["wsum"][k])

    def get(self, account):
        st = self.state[account]
        out = {}
        for f in self.fs:
            k = f.name
            if f.kind == "aggregate":
                out[k] = {"count": lambda: st["n"][k], "sum": lambda: st["s"][k],
                          "mean": lambda: st["s"][k] / st["n"][k] if st["n"][k] else None,
                          "share": lambda: st["s"][k] / st["n"][k] if st["n"][k] else None,
                          "share_known": lambda: st["s"][k] / st["n"][k] if st["n"][k] else None,
                          "max": lambda: st["mx"].get(k), "min": lambda: st["mn"].get(k),
                          "count_distinct": lambda: len(st["set"][k])}[f.agg]()
            elif f.kind == "peak":
                out[k] = st["peak"][k]
        for f in self.fs:
            if f.kind == "derived":
                try:
                    expr = f.expr.replace("greatest(", "max(").replace("least(", "min(")
                    out[f.name] = eval(expr, {"max": max, "min": min}, {k: (v or 0) for k, v in out.items()})
                except Exception:
                    out[f.name] = None
        return out


def parity(offline, online_values, features, tol=1e-3):
    """Share of accounts where online == offline (relative tolerance), per feature."""
    res = {}
    for f in features:
        if f.name not in offline or not any(f.name in v for v in online_values.values()):
            continue
        ok = n = 0
        for acc, v in online_values.items():
            a, b = offline.get(f.name, {}).get(acc), v.get(f.name)
            if a is None or (isinstance(a, float) and np.isnan(a)):
                ok += b is None or b == 0; n += 1
                continue
            n += 1
            ok += b is not None and abs(float(a) - float(b)) <= tol * max(1.0, abs(float(a)))
        res[f.name] = round(ok / max(n, 1), 4)
    return res
