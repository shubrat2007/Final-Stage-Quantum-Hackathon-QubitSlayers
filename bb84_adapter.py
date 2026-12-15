"""Adapter: Member 1's bb84_simulation.run_bb84_trial  ->  shared run_protocol interface.
    run_protocol(n, eve=False, noise=0.0, seed=None) -> dict
eve=True means Eve intercepts EVERY qubit (eve_prob = 1.0). Pass eve_prob=0.3 etc.
for partial interception. Member 1's code is not modified."""
import bb84_simulation as m1


def run_protocol(n=9000, eve=False, noise=0.0, seed=None, eve_prob=None):
    if eve_prob is None:
        eve_prob = 1.0 if eve else 0.0
    r = m1.run_bb84_trial(n_qubits=n, eve_prob=eve_prob, noise_prob=noise, seed=seed)
    return dict(
        alice_bits=r["alice_bits"], alice_bases=r["alice_bases"],
        bob_bases=r["bob_bases"], bob_bits=r["bob_bits"],
        sifted_key_a=r["alice_sifted_key"], sifted_key_b=r["bob_sifted_key"],
        sifted_len=r["sifted_key_length"], qber=r["qber"],
        sift_rate=r["sifted_key_efficiency"], security_verdict=r["security_verdict"],
    )
