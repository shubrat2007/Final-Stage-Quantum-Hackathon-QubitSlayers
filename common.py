"""Shared helpers (Member 2 copy; merge with Member 1's common.py).
Interface contract for every protocol:
    run_protocol(n, eve=False, noise=0.0, seed=None) -> dict with keys
    alice_bits, alice_bases, bob_bases, bob_bits,
    sifted_key_a, sifted_key_b, sifted_len, qber
Everything here is a NumPy STATE-VECTOR SIMULATION (no hardware)."""
import numpy as np

SQ = 1 / np.sqrt(2)
KET0, KET1 = np.array([1.0, 0.0]), np.array([0.0, 1.0])
KETP, KETM = np.array([SQ, SQ]), np.array([SQ, -SQ])
# basis 0 = Z (|0>,|1>), basis 1 = X (|+>,|->)
BASIS = np.array([[KET0, KET1], [KETP, KETM]])      # [basis][outcome] -> vector


def measure(states, bases, rng):
    """Projective measurement. states (n,2) real, bases (n,) in {0,1}.
    Returns outcomes (n,) and collapsed states (n,2) (Born rule)."""
    v0 = BASIS[bases, 0]                              # (n,2)
    p0 = np.sum(v0 * states, axis=1) ** 2
    out = (rng.random(len(bases)) >= p0).astype(int)  # 0 with prob p0
    return out, BASIS[bases, out]


def qber(a, b):
    return float(np.mean(a != b)) if len(a) else float("nan")
