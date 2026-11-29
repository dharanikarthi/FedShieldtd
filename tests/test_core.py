import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import average_precision_score

from fedshield.fl.federation import Bank, FedConfig, federate
from fedshield.fl.gbdt import GBDTParams
from fedshield.fl.privacy import DPAccountant, SecureAggregator, make_session
from fedshield.registry import SuspectRegistry


def _toy(n=6000, f=8, seed=0):
    r = np.random.RandomState(seed)
    X = r.randn(n, f).astype("float32")
    logit = 2 * X[:, 0] - 1.5 * X[:, 1] * (X[:, 2] > 0) - 3
    y = (r.rand(n) < 1 / (1 + np.exp(-logit))).astype(int)
    return X, y


def _banks(X, y, k=3):
    idx = np.array_split(np.arange(len(y)), k)
    w = np.where(y == 1, 5.0, 1.0)
    return [Bank(f"B{i}", X[s], y[s], w[s], X[s][:300], y[s][:300]) for i, s in enumerate(idx)]


def test_secure_aggregation_masks_cancel_exactly():
    maskers, publics = make_session(["A", "B", "C"])
    sa = SecureAggregator(["A", "B", "C"], session_seed=7, publics=publics)
    vs = [np.random.RandomState(i).randn(5, 3) * 1000 for i in range(3)]
    masked = [maskers[n].mask(v, 7, 0) for n, v in zip("ABC", vs)]
    # an individual masked vector reveals nothing recognisable
    assert np.corrcoef(masked[0].view(np.int64).astype(float), vs[0].ravel())[0, 1] < 0.5
    total = sa.unmask_sum(masked, (5, 3))
    assert np.allclose(total, sum(vs), atol=1e-5)


def test_aggregator_cannot_derive_masks_from_public_values():
    """Masks come from X25519 shared secrets: names, session and round (all public) are not enough."""
    import hashlib
    from fedshield.fl.privacy import SCALE
    maskers, publics = make_session(["A", "B"])
    v = np.random.RandomState(0).randn(50)
    masked = maskers["A"].mask(v, 3, 0)
    enc = np.round(v * SCALE).astype(np.int64).view(np.uint64)
    guess = np.frombuffer(hashlib.shake_256(b"A|B|3|0").digest(8 * v.size), dtype=np.uint64)
    assert not np.array_equal(masked - guess, enc)
    assert len(set((masked & np.uint64(1)).tolist())) > 1          # the lowest bit is masked too


def test_secure_aggregation_survives_a_dropout():
    """Bank C masks nothing this round (it dropped); A and B reveal their shares of C's key, the
    aggregator removes C's leftover masks, and the sum of A and B still decodes exactly."""
    names = ["A", "B", "C", "D"]
    maskers, publics = make_session(names)
    sa = SecureAggregator(names, session_seed=1, publics=publics)
    vs = {n: np.random.RandomState(i).randn(4, 6) * 50 for i, n in enumerate(names)}
    alive = ["A", "B", "D"]
    masked = [maskers[n].mask(vs[n], 1, 0) for n in alive]
    shares = {"C": [maskers[n].reveal_share("C") for n in alive[:3]]}
    total = sa.unmask_sum(masked, (4, 6), dropped=["C"], shares=shares, survivors=alive)
    assert np.allclose(total, sum(vs[n] for n in alive), atol=1e-5)


def test_federated_equals_pooled_with_same_bins():
    X, y = _toy()
    banks = _banks(X, y)
    p = dict(n_trees=15, max_depth=4, learning_rate=0.2, subsample=1.0, colsample=1.0)
    fed, log = federate(banks, FedConfig(params=GBDTParams(**p), secure_agg=True, byzantine=False,
                                         weighting=False), [f"f{i}" for i in range(8)])
    pool = Bank("pool", X, y, np.concatenate([b.w for b in banks]), X[:300], y[:300])
    cen, _ = federate([pool], FedConfig(params=GBDTParams(**p), secure_agg=False, byzantine=False,
                                        weighting=False), [f"f{i}" for i in range(8)], edges=log["edges"])
    assert abs(average_precision_score(y, fed.predict_proba(X)) -
               average_precision_score(y, cen.predict_proba(X))) < 1e-3


def test_gate_excludes_label_flipping_bank():
    X, y = _toy(9000)
    banks = _banks(X, y, 3)
    banks[2].attack = "label_flip"
    _, log = federate(banks, FedConfig(params=GBDTParams(n_trees=10, max_depth=3), byzantine=True,
                                       weighting=True), [f"f{i}" for i in range(8)])
    excluded = log["gate2"]["B2"]["rejected"] or sum("B2" in r["gate1_rejected"] for r in log["rounds"]) >= 5
    assert excluded


def test_dp_accountant_budget():
    sens = DPAccountant.sensitivity(10, 1.0, 0.25)
    sigma = DPAccountant.sigma_for_budget(8.0, 1e-5, 100, sens)
    acc = DPAccountant(1e-5)
    for _ in range(100):
        acc.spend(sens, sigma)
    assert acc.epsilon == pytest.approx(8.0, rel=1e-6)
    assert DPAccountant.sigma_for_budget(1.0, 1e-5, 100, sens) > sigma


def test_registry_hashes_and_excludes_publisher():
    reg = SuspectRegistry(b"k")
    reg.publish("Bank-A", ["ACCT_1"])
    assert "ACCT_1" not in str(dict(reg.entries))          # stores digests only
    assert reg.lookup(["ACCT_1", "ACCT_2"]) == [1, 0]
    assert reg.lookup(["ACCT_1"], exclude_bank="Bank-A") == [0]


def test_registry_features_never_use_own_label(tmp_path, monkeypatch):
    from fedshield.features import nfpc_master as nm
    # two accounts share a rare counterparty; only account 1 is a confirmed mule
    edges = pd.DataFrame({"acct": [1, 2, 3], "cp": [10, 10, 11], "is_credit": [True, True, True]})
    ips = pd.DataFrame({"acct": [1, 2], "ip": [5, 6]})
    monkeypatch.setattr(nm, "OUT", tmp_path)
    edges.to_parquet(tmp_path / "edges_full.parquet")
    ips.to_parquet(tmp_path / "ips_full.parquet")
    m = pd.DataFrame({"acct": [1, 2, 3]})
    f = nm.registry_features(m, np.array([0, 1, 1]), np.array([True, False, False]), "fed")
    assert f.loc[0, "reg_cp_flagged"] == 0        # the mule's own label does not flag itself
    assert f.loc[1, "reg_cp_flagged"] == 1        # its neighbour (other bank) is flagged
    loc = nm.registry_features(m, np.array([0, 1, 1]), np.array([True, False, False]), "local")
    assert loc.loc[1, "reg_cp_flagged"] == 0      # local scope: Bank-1 cannot see Bank-0's confirmation


def test_leakage_columns_blocked():
    from fedshield.experiments.nfpc import NON_FEATURES
    from fedshield.features.nfpc_master import BLOCKED
    for c in ["account_status", "freeze_date", "unfreeze_date", "mule_flag_date", "alert_reason", "flagged_by_branch",
              "days_since_kyc"]:
        assert c in BLOCKED or c in NON_FEATURES


def test_registry_canonical_identifiers_match_across_formats():
    from fedshield.registry import canonical_account, canonical_mobile
    assert canonical_account("0012-3456 7890", "BNKA0001234") == canonical_account("bnka_001234567890") == "BNKA_001234567890"
    assert canonical_mobile("098765 43210") == canonical_mobile("+91-98765-43210") == "+919876543210"
    reg = SuspectRegistry()
    reg.publish("A", ["BNKA_001234567890"])
    assert reg.lookup(["0012-3456-7890"], bank_code="BNKA")[0] == 1
    assert SuspectRegistry(canonical=False).digest("0012-3456-7890") != reg.digest("BNKA_001234567890")


def test_registry_placeholder_guard():
    reg = SuspectRegistry()
    reg.publish("B", ["0000000000", "NA", ""])
    assert reg.stats()["rejected"]["placeholder_value"] == 3 and reg.stats()["digests"] == 0
    reg.publish("B", ["BNKB_504183920117"] * 80, record_ids=list(range(80)))     # one hash, 80 different records
    reg.publish("B", ["BNKB_111122223333"] * 5, record_ids=[7] * 5)              # same record repeated: fine
    assert reg.lookup(["BNKB_504183920117"])[0] == 0
    assert reg.lookup(["BNKB_111122223333"])[0] == 1


def test_label_polarity_detects_inverted_labels():
    from fedshield.fl.onboarding import label_polarity
    X, y = _toy()
    banks = _banks(X, y)
    cfg = FedConfig(params=GBDTParams(n_trees=30, max_depth=3, n_bins=32), byzantine=False, weighting=False)
    model, _ = federate(banks[:2], cfg, [f"f{i}" for i in range(X.shape[1])])
    b = banks[2]
    assert label_polarity(model, b.X, b.y, n_boot=50)["verdict"] == "consistent"
    assert label_polarity(model, b.X, 1 - b.y, n_boot=50)["verdict"] == "inverted"


def test_recalibration_keeps_ranking_and_em_prior_tracks_shift():
    from fedshield.eval.calibration import ece, em_prior, isotonic_fit
    r = np.random.RandomState(0)
    y = (r.rand(20000) < 0.03).astype(int)
    raw = np.clip(0.5 * y + 0.3 * r.rand(20000), 0, 1)        # ranks well, badly calibrated
    iso = isotonic_fit(raw[:10000], y[:10000])
    p = iso.predict(raw[10000:])
    assert ece(p, y[10000:]) < ece(raw[10000:], y[10000:])
    assert average_precision_score(y[10000:], p) >= average_precision_score(y[10000:], raw[10000:]) - 1e-9
    sel = np.concatenate([np.where(y[10000:] == 1)[0], np.where(y[10000:] == 0)[0][::3]])
    assert em_prior(p[sel], y[:10000].mean()) > 2 * y[:10000].mean()
