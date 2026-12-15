"""QRNG - NumPy SIMULATION of a single-qubit quantum random number generator.
Ideal source: |0> -> Hadamard -> |+> -> measure Z -> P(0)=P(1)=1/2 (Born rule).
Imperfect sources (to show the tests can FAIL):
  biased      : rotation error, Ry(pi/2 + err)|0>  -> P(1) != 1/2
  correlated  : after-pulse-like memory, bit repeats previous bit with prob `rho`
Remember: this is a simulation; the randomness here comes from NumPy's PRNG,
a real QRNG gets it from a physical measurement. State this in the report.
Post-processing: von Neumann extractor (removes bias, not correlation).
Tests (NIST SP 800-22 style, alpha = 0.01): monobit, runs, chi-square on 4-bit
nibbles, lag-1 serial correlation."""
import numpy as np
from scipy.special import erfc
from scipy.stats import chi2, norm


def generate(n, source="ideal", seed=None, err=0.0, rho=0.0):
    rng = np.random.default_rng(seed)
    # Ry(theta)|0> has P(1)=sin^2(theta/2); ideal Hadamard-like theta = pi/2
    p1 = np.sin((np.pi / 2 - err) / 2) ** 2 if source == "biased" else 0.5
    bits = (rng.random(n) < p1).astype(np.uint8)
    if source == "correlated":
        rep = rng.random(n) < rho
        for i in np.nonzero(rep)[0]:          # repeat previous bit
            if i: bits[i] = bits[i - 1]
    return bits


def von_neumann(bits):
    b = bits[: len(bits) // 2 * 2].reshape(-1, 2)
    m = b[:, 0] != b[:, 1]
    return b[m, 0].astype(np.uint8)


def t_monobit(b):
    n = len(b); s = np.abs(np.sum(2 * b.astype(int) - 1))
    return float(erfc(s / np.sqrt(2 * n)))


def t_runs(b):
    n = len(b); pi = b.mean()
    if abs(pi - 0.5) >= 2 / np.sqrt(n): return 0.0
    v = 1 + int(np.sum(b[1:] != b[:-1]))
    return float(erfc(abs(v - 2 * n * pi * (1 - pi)) / (2 * np.sqrt(2 * n) * pi * (1 - pi))))


def t_nibble_chi2(b):
    m = len(b) // 4 * 4
    x = b[:m].reshape(-1, 4) @ np.array([8, 4, 2, 1])
    obs = np.bincount(x, minlength=16); exp = len(x) / 16
    return float(chi2.sf(np.sum((obs - exp) ** 2 / exp), 15))


def t_serial(b):
    n = len(b); x = 2 * b.astype(float) - 1
    r = np.sum(x[:-1] * x[1:]) / (n - 1)
    return float(2 * norm.sf(abs(r) * np.sqrt(n - 1)))


TESTS = {"monobit": t_monobit, "runs": t_runs, "nibble_chi2": t_nibble_chi2, "serial_lag1": t_serial}


def run_suite(bits):
    return {k: f(bits) for k, f in TESTS.items()}


if __name__ == "__main__":
    for s, kw in [("ideal", {}), ("biased", {"err": 0.02}), ("correlated", {"rho": 0.02})]:
        print(s, {k: round(v, 4) for k, v in run_suite(generate(100000, s, seed=1, **kw)).items()})
