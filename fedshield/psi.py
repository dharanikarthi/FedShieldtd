"""Private set intersection (Diffie-Hellman / commutative-blinding PSI) between two member banks.

Bank X holds set S_X (e.g. rare counterparties of its confirmed mules), bank Y holds S_Y (counterparties
of its own customers). Y learns which of ITS items are also in S_X, and nothing else; X learns only |S_Y|.
No central registry and no shared key are needed.

    1. both hash items into the group:      h(x) = H(x)^2 mod p           (quadratic residues, prime order q)
    2. X sends  {h(x)^a}                    (shuffled)
    3. Y sends  {h(y)^b} in its own order, and returns X's list raised again: {h(x)^(ab)}
    4. X returns Y's list raised again:     {h(y)^(ba)} in Y's order
    5. Y compares: h(y)^(ab) ∈ {h(x)^(ab)}  ->  y is in the intersection

Group: RFC 3526 2048-bit MODP safe prime. Semi-honest security under the decisional Diffie-Hellman
assumption. Pure Python: about 1 ms per exponentiation, fine for thousands of items per pair.
"""
import hashlib
import secrets

P = int(
    "FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD129024E088A67CC74020BBEA63B139B22514A08798E3404DD"
    "EF9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7ED"
    "EE386BFB5A899FA5AE9F24117C4B1FE649286651ECE45B3DC2007CB8A163BF0598DA48361C55D39A69163FA8FD24CF5F"
    "83655D23DCA3AD961C62F356208552BB9ED529077096966D670C354E4ABC9804F1746C08CA18217C32905E462E36CE3B"
    "E39E772C180E86039B2783A2EC07A28FB5C55DF06F4C52C9DE2BCBF6955817183995497CEA956AE515D2261898FA0510"
    "15728E5A8AACAA68FFFFFFFFFFFFFFFF", 16)
Q = (P - 1) // 2


def _h(item):
    x = int.from_bytes(hashlib.sha256(b"fedshield-psi|" + str(item).encode()).digest() * 8, "big") % P
    return pow(x, 2, P)


class Party:
    def __init__(self, items):
        self.items = list(dict.fromkeys(items))
        self.k = secrets.randbelow(Q - 2) + 1

    def blind(self):
        out = [pow(_h(x), self.k, P) for x in self.items]
        secrets.SystemRandom().shuffle(out) if not hasattr(self, "_keep_order") else None
        return out

    def blind_ordered(self):
        return [pow(_h(x), self.k, P) for x in self.items]

    def reblind(self, values):
        return [pow(v, self.k, P) for v in values]


def intersect(holder_items, querier_items):
    """Run the protocol; returns (items of the querier in the intersection, bytes exchanged)."""
    X, Y = Party(holder_items), Party(querier_items)
    a = X.blind()                         # X -> Y   (shuffled)
    b = Y.blind_ordered()                 # Y -> X   (Y's order)
    ab = set(Y.reblind(a))                # Y computes h(x)^(ab)
    ba = X.reblind(b)                     # X -> Y   h(y)^(ba), Y's order
    found = [y for y, v in zip(Y.items, ba) if v in ab]
    sent = (len(a) + len(b) + len(ba)) * 256
    return found, sent
