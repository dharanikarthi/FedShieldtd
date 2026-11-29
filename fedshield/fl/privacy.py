"""Privacy layers for the histogram protocol.

SecureAggregator — pairwise additive masking (Bonawitz et al. 2017, without the
  dropout-recovery part). Each pair of banks agrees a secret by X25519 key exchange;
  the mask is SHAKE-256 of that secret and the query counter. Bank i adds it, bank j
  subtracts it. The aggregator sees only public keys, so it cannot derive any mask. Values are fixed-point
  encoded into uint64 (mod 2^64) so masks cancel exactly. The aggregator only
  ever sees masked vectors and their (exact) sum.

DPAccountant — record-level Gaussian mechanism with zero-concentrated DP
  accounting. Each tree level is one query on the bank's histograms; one record
  falls in exactly one bin per feature, so with |g| <= c_g, |h| <= c_h the L2
  sensitivity of a level query is sqrt(F * (c_g^2 + c_h^2)).
  rho per query = Δ² / (2σ²); rho composes additively;
  ε(δ) = rho + 2·sqrt(rho·ln(1/δ))   (Bun & Steinke 2016).
"""
import hashlib
import math

import numpy as np

SCALE = 2 ** 24   # fixed-point precision for secure aggregation


PRIME = 2 ** 521 - 1          # Mersenne prime field for Shamir shares of 256-bit keys
SHARE_BYTES = 66


def shamir_split(secret, n, t):
    """n points of a random degree-(t-1) polynomial with f(0) = secret; any t rebuild it."""
    import secrets as _s
    coef = [secret] + [_s.randbelow(PRIME) for _ in range(t - 1)]
    return [(x, sum(c * pow(x, i, PRIME) for i, c in enumerate(coef)) % PRIME) for x in range(1, n + 1)]


def shamir_join(points):
    tot = 0
    for i, (xi, yi) in enumerate(points):
        num = den = 1
        for j, (xj, _) in enumerate(points):
            if i != j:
                num = num * (-xj) % PRIME
                den = den * (xi - xj) % PRIME
        tot = (tot + yi * num * pow(den, PRIME - 2, PRIME)) % PRIME
    return tot


class PartyKey:
    """A bank's X25519 key pair for one federation session. The private key never leaves the bank;
    only the public key is published (via the aggregator) to the other members."""

    def __init__(self):
        from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
        self._sk = X25519PrivateKey.generate()
        self.public = self._sk.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)

    def _raw(self):
        from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
        return self._sk.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())

    @classmethod
    def from_private(cls, raw):
        from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
        k = cls.__new__(cls)
        k._sk = X25519PrivateKey.from_private_bytes(raw)
        k.public = k._sk.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        return k

    def shared(self, peer_public):
        from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PublicKey
        return self._sk.exchange(X25519PublicKey.from_public_bytes(peer_public))


class BankMasker:
    """Runs inside a bank. Pairwise mask with peer j = SHAKE-256(ECDH(sk_i, pk_j) || session || query):
    both banks of a pair derive the same mask, nobody else can (the aggregator sees public keys only)."""

    def __init__(self, name, key, peer_publics):
        self.name = name
        self._key = key
        self._shared = {o: key.shared(pk) for o, pk in peer_publics.items() if o != name}
        self._held = {}                      # shares of OTHER banks' keys, held for dropout recovery

    # ---- dropout recovery (Bonawitz et al. 2017, key-sharing part) --------------------------------
    def make_shares(self, t):
        """Shamir-share this bank's private key, t of n, one share per peer, each encrypted with the
        pairwise secret so the aggregator relaying them cannot read any."""
        peers = sorted(self._shared)
        pts = shamir_split(int.from_bytes(self._key._raw(), "big"), len(peers) + 1, t)
        out = {}
        for x, (o, (xi, yi)) in zip(range(len(peers)), zip(peers, pts[1:])):
            pad = hashlib.shake_256(self._shared[o] + b"share").digest(SHARE_BYTES)
            out[o] = (xi, bytes(a ^ b for a, b in zip(yi.to_bytes(SHARE_BYTES, "big"), pad)))
        return out

    def receive_share(self, owner, blob):
        xi, enc = blob
        pad = hashlib.shake_256(self._shared[owner] + b"share").digest(SHARE_BYTES)
        self._held[owner] = (xi, int.from_bytes(bytes(a ^ b for a, b in zip(enc, pad)), "big"))

    def reveal_share(self, dropped):
        """Given only when `dropped` has failed to send this round's masked vector."""
        return self._held[dropped]

    def mask(self, vec, session, query):
        enc = np.round(vec.ravel() * SCALE).astype(np.int64).view(np.uint64)
        tag = int(session).to_bytes(8, "little") + int(query).to_bytes(8, "little")
        for other, sec in self._shared.items():
            m = np.frombuffer(hashlib.shake_256(sec + tag).digest(8 * enc.size), dtype=np.uint64)
            enc = enc + m if self.name < other else enc - m       # full 64-bit masks: every bit is hidden
        return enc


class SecureAggregator:
    """Runs at the operator. Holds only the members' public keys and the query counter."""

    def __init__(self, party_names, session_seed=0, publics=None):
        self.names = list(party_names)
        self.session = session_seed
        self.round = 0
        self.publics = dict(publics or {})
        self.log = []

    def unmask_sum(self, masked, shape, dropped=None, shares=None, survivors=None):
        """Sum masked vectors; pairwise masks cancel mod 2^64, leaving only the total.
        If banks dropped out after masking began, `shares` ({dropped: [share, ...]}, at least t from
        survivors) rebuild each dropped bank's key, and its leftover masks with every survivor are removed."""
        tot = np.zeros_like(masked[0])
        for m in masked:
            tot = tot + m
        for d in dropped or []:
            sk = shamir_join(shares[d]).to_bytes(32, "big")
            dk = PartyKey.from_private(sk)
            tag = int(self.session).to_bytes(8, "little") + int(self.round).to_bytes(8, "little")
            for j in survivors:
                m = np.frombuffer(hashlib.shake_256(dk.shared(self.publics[j]) + tag).digest(8 * tot.size), dtype=np.uint64)
                tot = tot - m if j < d else tot + m          # undo the survivor's half of the pair
        self.round += 1
        return (tot.view(np.int64).astype(np.float64) / SCALE).reshape(shape)


def make_session(names):
    """Key set-up for one run: each bank makes a key pair and publishes the public half, derives its
    pairwise secrets, and Shamir-shares its private key with the others (majority threshold) so a bank
    that drops out mid-round can be recovered. Returns (bank-side maskers, public keys)."""
    keys = {n: PartyKey() for n in names}
    publics = {n: k.public for n, k in keys.items()}
    maskers = {n: BankMasker(n, keys[n], publics) for n in names}
    if len(names) >= 3:                       # key shares for dropout recovery, threshold = majority
        t = len(names) // 2 + 1
        for n, mk in maskers.items():
            for peer, blob in mk.make_shares(t).items():   # relayed by the aggregator, encrypted per pair
                maskers[peer].receive_share(n, blob)
    return maskers, publics


class DPAccountant:
    def __init__(self, delta=1e-5):
        self.delta = delta
        self.rho = 0.0
        self.queries = 0

    @staticmethod
    def sensitivity(n_features, c_g, c_h):
        return math.sqrt(n_features * (c_g ** 2 + c_h ** 2))

    def spend(self, sensitivity, sigma):
        self.rho += sensitivity ** 2 / (2 * sigma ** 2)
        self.queries += 1

    @property
    def epsilon(self):
        if self.rho == 0:
            return 0.0
        return self.rho + 2 * math.sqrt(self.rho * math.log(1 / self.delta))

    @staticmethod
    def sigma_for_budget(eps, delta, n_queries, sensitivity):
        """Noise multiplier so that n_queries Gaussian queries hit (eps, delta)."""
        # solve rho + 2 sqrt(rho L) = eps for rho
        L = math.log(1 / delta)
        r = (math.sqrt(L + eps) - math.sqrt(L)) ** 2
        rho_q = r / n_queries
        return sensitivity / math.sqrt(2 * rho_q)
