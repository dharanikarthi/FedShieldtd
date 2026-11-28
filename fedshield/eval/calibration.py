"""Calibration, prior-shift estimation and federated calibration.

A score ranks accounts; a probability says how likely each one is. Recalibration fixes the second
without touching the first (any increasing map keeps the order, so AUC / AUC-PR are unchanged).

  isotonic_fit        per-bank recalibration on the bank's OWN validation rows
  ece / brier         how far stated probabilities are from observed mule rates
  em_prior            Saerens-Latinne-Decaestecker EM: estimate a bank's CURRENT mule rate from
                      unlabelled scores alone (prior shift shows up before any confirmation arrives)
  federated_hist_cal  banks send only per-score-bin (accounts, mules) counts of their validation rows,
                      summed by secure aggregation; the network fits one calibration curve that a
                      bank with almost no labels can use on day one
"""
import numpy as np
from sklearn.isotonic import IsotonicRegression

BINS = np.array([0, .01, .02, .05, .1, .2, .3, .4, .5, .6, .7, .8, .9, .95, .98, 1.0001])


def ece(p, y, bins=BINS):
    p, y = np.asarray(p, float), np.asarray(y, float)
    e = 0.0
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (p >= lo) & (p < hi)
        if m.any():
            e += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(e)


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def reliability(p, y, bins=BINS):
    out = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (p >= lo) & (p < hi)
        if m.sum():
            out.append({"band": f"{lo:.2f}-{min(hi, 1):.2f}", "n": int(m.sum()),
                        "predicted": round(float(p[m].mean()), 4), "observed": round(float(y[m].mean()), 4)})
    return out


def isotonic_fit(p_val, y_val):
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
    iso.fit(np.asarray(p_val, float), np.asarray(y_val, float))
    return iso


def em_prior(p, train_prior, iters=200, tol=1e-6):
    """Estimate the new class prior from calibrated probabilities p (calibrated under train_prior)."""
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    q = float(train_prior)
    for _ in range(iters):
        num = (q / train_prior) * p
        den = num + ((1 - q) / (1 - train_prior)) * (1 - p)
        q_new = float(np.mean(num / den))
        if abs(q_new - q) < tol:
            q = q_new
            break
        q = q_new
    return q


def bin_counts(p, y, edges):
    """What a bank sends for federated calibration: per score bin, (accounts, mules). Nothing else."""
    idx = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, len(edges) - 2)
    n = np.bincount(idx, minlength=len(edges) - 1).astype(float)
    k = np.bincount(idx, weights=np.asarray(y, float), minlength=len(edges) - 1)
    return np.stack([n, k])


def federated_hist_cal(per_bank_counts, edges, prior=1.0):
    """Sum the banks' (masked) bin counts and fit a monotone curve on the bin centres."""
    tot = np.sum(per_bank_counts, axis=0)
    n, k = tot
    rate = (k + prior * 0.03) / (n + prior)              # tiny smoothing toward a ~3% base rate
    centres = (edges[:-1] + edges[1:]) / 2
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
    keep = n > 0
    iso.fit(centres[keep], rate[keep], sample_weight=n[keep])
    return iso
