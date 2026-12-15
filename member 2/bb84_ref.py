"""Reference BB84 on the same state-vector engine, ONLY for the B92/E91 comparison.
Replace with Member 1's bb84.run_protocol when ready (same interface)."""
import numpy as np
from common import *


def run_protocol(n=9000, eve=False, noise=0.0, seed=None):
    rng = np.random.default_rng(seed)
    a_bits, a_bases = rng.integers(0, 2, n), rng.integers(0, 2, n)
    states = BASIS[a_bases, a_bits]
    if eve:
        _, states = measure(states, rng.integers(0, 2, n), rng)
    b_bases = rng.integers(0, 2, n)
    b_bits, _ = measure(states, b_bases, rng)
    b_bits = b_bits ^ (rng.random(n) < noise)
    keep = a_bases == b_bases
    ka, kb = a_bits[keep], b_bits[keep]
    return dict(alice_bits=a_bits, alice_bases=a_bases, bob_bases=b_bases, bob_bits=b_bits,
                sifted_key_a=ka, sifted_key_b=kb, sifted_len=int(keep.sum()),
                qber=qber(ka, kb), sift_rate=float(keep.mean()))
