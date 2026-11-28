"""Unsupervised network-structure features from the account-counterparty graph (no labels used).

The bipartite graph links each account to the counterparties it transacts with (edges_full).
  gr_pagerank          PageRank of the account in the bipartite graph (personalisation uniform)
  gr_cp_deg_mean/max   how popular the account's counterparties are (merchants vs one-off parties)
  gr_rare_cp_share     share of counterparties seen at <= 3 accounts (private, ring-like ties)
  gr_2hop_accounts     accounts reachable through a shared RARE counterparty (ring neighbourhood)
  gr_ring_size         size of the account's connected component in the rare-counterparty projection
  gr_ring_density      shared rare counterparties per neighbour (tight rings share many)

    python -m fedshield.features.graph        # -> work/nfpc/graph_full.parquet
"""
import time

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components

from fedshield.config import WORK

OUT = WORK / "nfpc" / "graph_full.parquet"
RARE = 3


def build(mode="full"):
    t0 = time.time()
    e = pd.read_parquet(WORK / "nfpc" / f"edges_{mode}.parquet", columns=["acct", "cp"]).drop_duplicates()
    acc_codes, acc = pd.factorize(e["acct"])
    cp_codes, _ = pd.factorize(e["cp"])
    na, nc = len(acc), int(cp_codes.max()) + 1
    B = sp.csr_matrix((np.ones(len(e), np.float32), (acc_codes, cp_codes)), shape=(na, nc))
    deg_a = np.asarray(B.sum(1)).ravel()
    deg_c = np.asarray(B.sum(0)).ravel()
    # bipartite PageRank by power iteration on the (na + nc) graph
    n = na + nc
    inv_a, inv_c = 1 / np.maximum(deg_a, 1), 1 / np.maximum(deg_c, 1)
    Bt = B.T.tocsr()
    pa, pc = np.full(na, 1 / n), np.full(nc, 1 / n)
    d = 0.85
    for _ in range(40):
        new_c = d * (Bt @ (pa * inv_a)) + (1 - d) / n
        new_a = d * (B @ (pc * inv_c)) + (1 - d) / n
        delta = np.abs(new_a - pa).sum() + np.abs(new_c - pc).sum()
        pa, pc = new_a, new_c
        if delta < 1e-9:
            break
    cpdeg = B.multiply(deg_c[None, :]).tocsr()
    deg_sum = np.asarray(cpdeg.sum(1)).ravel()
    deg_max = cpdeg.max(axis=1).toarray().ravel()
    rare_mask = (deg_c <= RARE) & (deg_c >= 2)
    R = B[:, rare_mask]
    n_rare = np.asarray(B[:, deg_c <= RARE].sum(1)).ravel()
    # projection: accounts sharing a rare counterparty
    P = (R @ R.T).tocsr()
    P.setdiag(0)
    P.eliminate_zeros()
    two_hop = np.diff(P.indptr)
    shared = np.asarray(P.sum(1)).ravel()
    ncomp, lab = connected_components(P, directed=False)
    comp_size = np.bincount(lab)[lab]
    f = pd.DataFrame({"acct": acc.astype(np.int64),
                      "gr_pagerank": (pa * n).astype("float32"),
                      "gr_cp_deg_mean": (deg_sum / np.maximum(deg_a, 1)).astype("float32"),
                      "gr_cp_deg_max": deg_max.astype("float32"),
                      "gr_rare_cp_share": (n_rare / np.maximum(deg_a, 1)).astype("float32"),
                      "gr_2hop_accounts": two_hop.astype("float32"),
                      "gr_ring_size": np.where(two_hop > 0, comp_size, 0).astype("float32"),
                      "gr_ring_density": (shared / np.maximum(two_hop, 1)).astype("float32")})
    f.to_parquet(OUT, index=False)
    print(f"graph features: {len(f):,} accounts, {nc:,} counterparties, {int(rare_mask.sum()):,} shared rare "
          f"counterparties, {ncomp:,} components ({time.time() - t0:.0f}s)")
    return f


if __name__ == "__main__":
    build()
