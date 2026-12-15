"""E91 (Ekert 1991) - entanglement-based QKD, NumPy simulation of the singlet state.
Singlet, measurements in one plane at angles th: correlation E = -cos(tha - thb).
Alice angles A = {0, 45, 90} deg, Bob angles B = {45, 90, 135} deg (standard choice).
  * Same angle (A2=B1=45, A3=B2=90) -> perfectly anti-correlated -> KEY (Bob flips his bit).
  * (A1,B1),(A1,B3),(A3,B1),(A3,B3) -> CHSH: S = E11 - E13 + E31 + E33, |S| = 2*sqrt(2) ideal.
    Local hidden variable / separable bound |S| <= 2 -> |S| <= 2 means "no entanglement => don't trust".
Eve: intercepts Bob's half, measures at a random angle from B, resends a product state.
Noise (assumption): Bob's outcome flipped with prob `noise` (scales E by 1-2p)."""
import numpy as np
from common import qber

A = np.deg2rad([0, 45, 90])
B = np.deg2rad([45, 90, 135])


def run_protocol(n=9000, eve=False, noise=0.0, seed=None):
    rng = np.random.default_rng(seed)
    ia, ib = rng.integers(0, 3, n), rng.integers(0, 3, n)
    ta, tb = A[ia], B[ib]
    a = rng.choice([-1, 1], n)                                  # Alice outcome, uniform
    if not eve:
        p_eq = (1 - np.cos(ta - tb)) / 2                        # singlet: P(equal)
        b = np.where(rng.random(n) < p_eq, a, -a)
    else:
        te = B[rng.integers(0, 3, n)]                           # Eve's measuring angle
        e = np.where(rng.random(n) < (1 - np.cos(ta - te)) / 2, a, -a)
        # Eve resends spin-1/2 pointing along (te, outcome e); Bob measures at tb
        b = np.where(rng.random(n) < (1 + np.cos(te - tb)) / 2, e, -e)
    b = np.where(rng.random(n) < noise, -b, b)
    # --- key: matching angles (A2,B1) and (A3,B2); Bob inverts to undo anticorrelation
    key = ((ia == 1) & (ib == 0)) | ((ia == 2) & (ib == 1))
    ka, kb = ((a[key] + 1) // 2), ((-b[key] + 1) // 2)
    # --- CHSH
    def E(i, j):
        m = (ia == i) & (ib == j)
        return float(np.mean(a[m] * b[m]))
    S = E(0, 0) - E(0, 2) + E(2, 0) + E(2, 2)
    return dict(alice_bits=(a + 1) // 2, alice_bases=ia, bob_bases=ib,
                bob_bits=(b + 1) // 2, sifted_key_a=ka, sifted_key_b=kb,
                sifted_len=int(key.sum()), qber=qber(ka, kb), chsh_s=S,
                sift_rate=float(key.mean()))


if __name__ == "__main__":
    for kw in ({}, {"eve": True}, {"noise": 0.05}):
        r = [run_protocol(90000, seed=s, **kw) for s in range(20)]
        print(kw, "sift=%.3f qber=%.3f |S|=%.3f" % (
            np.mean([x["sift_rate"] for x in r]), np.mean([x["qber"] for x in r]),
            np.mean([abs(x["chsh_s"]) for x in r])))
