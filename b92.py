"""B92 two-state QKD (Bennett 1992) - NumPy state-vector simulation.
Alice: bit 0 -> |0>, bit 1 -> |+>  (non-orthogonal).
Bob: random basis Z or X.  Conclusive ONLY if
     Z-basis & outcome 1 -> Alice sent |+>  -> bit 1
     X-basis & outcome 1 (|->) -> Alice sent |0> -> bit 0
Bob announces WHICH positions were conclusive (not his basis). Ideal sift rate = 1/4.
Noise model (assumption): Bob's detected outcome is flipped with prob `noise`.
Eve: intercept-resend in a random Z/X basis, resends the collapsed state."""
import numpy as np
from common import *


def run_protocol(n=4000, eve=False, noise=0.0, seed=None):
    rng = np.random.default_rng(seed)
    a_bits = rng.integers(0, 2, n)
    states = np.where(a_bits[:, None] == 0, KET0, KETP)        # (n,2)
    if eve:
        e_bases = rng.integers(0, 2, n)
        _, states = measure(states, e_bases, rng)
    b_bases = rng.integers(0, 2, n)
    out, _ = measure(states, b_bases, rng)
    out = out ^ (rng.random(n) < noise)
    conclusive = out == 1
    b_bits = np.where(b_bases == 0, 1, 0)                      # Z->1, X->0
    ka, kb = a_bits[conclusive], b_bits[conclusive]
    return dict(alice_bits=a_bits, alice_bases=np.full(n, -1), bob_bases=b_bases,
                bob_bits=b_bits, sifted_key_a=ka, sifted_key_b=kb,
                sifted_len=int(conclusive.sum()), qber=qber(ka, kb),
                sift_rate=float(conclusive.mean()))


if __name__ == "__main__":
    for kw in ({}, {"eve": True}, {"noise": 0.05}):
        r = [run_protocol(20000, seed=s, **kw) for s in range(20)]
        print(kw, "sift=%.3f qber=%.3f" % (np.mean([x["sift_rate"] for x in r]),
                                             np.mean([x["qber"] for x in r])))
