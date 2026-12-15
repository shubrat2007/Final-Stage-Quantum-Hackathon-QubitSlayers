"""Trusted-node QKD network: chain  Alice - R1 - ... - Bob  (NumPy SIMULATION).

Every link runs its own BB84 (Member 1's code through bb84_adapter, fallback bb84_ref).
Per link:  BB84 -> sift -> publicly compare a random 10% sample (QBER check; abort if > 11%)
           -> discard the sample -> (optionally) ideal error correction.
Key forwarding (one-time-pad hop by hop), with K_i = key of link i:
    end-to-end key E = K_1  (Alice and R1 share it)
    R1 -> R2 : E xor K_2     (public message, only R2 can undo it)
    R2 -> R3 : E xor K_3 ... Bob XORs with K_last and recovers E.
TRUST ASSUMPTION: every relay learns E in the clear. If any relay is dishonest, E is exposed.
Not modelled: authentication of the classical channel, privacy amplification, real error
correction, photon loss. ideal_ec=True replaces the receiver's copy of each link key by the
sender's copy (assumes perfect reconciliation); ideal_ec=False keeps raw errors, which then
ACCUMULATE along the chain (XOR of per-link errors)."""
import numpy as np

try:
    import bb84_adapter as _bb84
    BB84_SOURCE = "Member 1 BB84 via bb84_adapter"
except ImportError:
    import bb84_ref as _bb84
    BB84_SOURCE = "stand-in bb84_ref"

QBER_LIMIT = 0.11          # per-link abort threshold (BB84 criterion, as in Member 1's code)


def _bb84_run(n, noise, eve_prob, seed):
    try:
        return _bb84.run_protocol(n, noise=noise, seed=seed, eve_prob=eve_prob)
    except TypeError:                                # stand-in has no partial Eve
        return _bb84.run_protocol(n, eve=eve_prob > 0, noise=noise, seed=seed)


def run_link(n, noise=0.0, eve_prob=0.0, seed=0, sample_frac=0.1, ideal_ec=True):
    r = _bb84_run(n, noise, eve_prob, seed)
    ka, kb = np.asarray(r["sifted_key_a"], np.uint8), np.asarray(r["sifted_key_b"], np.uint8)
    rng = np.random.default_rng(seed + 7_777_777)
    m = int(round(sample_frac * len(ka)))
    sample = rng.permutation(len(ka))[:m]
    est = float(np.mean(ka[sample] != kb[sample])) if m else float("nan")
    keep = np.ones(len(ka), bool); keep[sample] = False
    ka, kb = ka[keep], kb[keep]
    residual = float(np.mean(ka != kb)) if len(ka) else float("nan")
    if ideal_ec:
        kb = ka.copy()
    return dict(ka=ka, kb=kb, est_qber=est, residual_error=residual, key_len=len(ka),
                aborted=bool(est > QBER_LIMIT))


def run_network(n_links=3, n=2000, noise=0.0, eve_on=None, ideal_ec=True, seed=0):
    """eve_on: {link_number(1-based): eve_prob}. Returns a dict; success=False if any link aborts."""
    eve_on = eve_on or {}
    links = [run_link(n, noise, eve_on.get(i + 1, 0.0), seed * 1000 + i, ideal_ec=ideal_ec)
             for i in range(n_links)]
    out = dict(n_links=n_links, link_qber=[l["est_qber"] for l in links],
               aborted_links=[i + 1 for i, l in enumerate(links) if l["aborted"]])
    out["success"] = not out["aborted_links"]
    if not out["success"]:
        return out
    L = min(l["key_len"] for l in links)
    E, cur = links[0]["ka"][:L], links[0]["kb"][:L]      # R1's copy of K_1
    for i in range(1, n_links):
        msg = cur ^ links[i]["ka"][:L]                   # relay i sends E xor K_{i+1} (public)
        cur = msg ^ links[i]["kb"][:L]                   # next node undoes it with its copy
    out.update(alice_key=E, bob_key=cur, key_len=L, e2e_ber=float(np.mean(E != cur)),
               keys_match=bool(np.array_equal(E, cur)),
               nodes_that_see_key=["Alice"] + [f"R{i}" for i in range(1, n_links)] + ["Bob"])
    return out


# ---- tiny application: use the agreed key in a one-time-pad message --------------------------
def text_to_bits(t):  return np.unpackbits(np.frombuffer(t.encode(), np.uint8))
def bits_to_text(b):  return np.packbits(b).tobytes().decode(errors="replace")

def otp(bits, key):
    if len(key) < len(bits): raise ValueError("key shorter than message")
    return bits ^ key[:len(bits)]
