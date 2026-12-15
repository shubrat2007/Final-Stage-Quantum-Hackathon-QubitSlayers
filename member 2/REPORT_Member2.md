# Member 2 report section: B92, E91, QRNG

**Output type: SIMULATION** (NumPy state-vector / singlet-correlation models). No hardware, no optical setup.
**Software:** Python 3.13, NumPy 2.5.3, SciPy 1.18.1, Matplotlib 3.11.2. No Qiskit.

## 1. Assumptions and simplifications (record per brief)
| Item | Assumption |
|---|---|
| Channel | Lossless; no photon loss, dark counts, or detector inefficiency |
| Noise model | With probability *p*, Bob's measured outcome is flipped (same model for BB84, B92, E91 so results are comparable) |
| Eve | Intercept-resend, random basis/angle; resends the collapsed state. Only attack tested |
| Classical channel | Authenticated and public; no error correction or privacy amplification modelled |
| B92 | Alice: 0→\|0⟩, 1→\|+⟩. Bob picks Z or X at random; only outcome "1" is conclusive. Bob announces conclusive positions, not bases |
| E91 | Ideal singlet pairs. Alice angles {0°,45°,90°}, Bob {45°,90°,135°}. Key from the two matching-angle pairs (2/9 of pairs); CHSH from four others |
| QRNG | Hadamard on \|0⟩ then Z measurement, simulated with Born-rule sampling. **The randomness itself comes from NumPy's PRNG**, so this demonstrates the method and the tests, not physical randomness |
| Trials | 9,000 qubits (or pairs) per run, **100 runs per point**, noise 0–15% in 1% steps, with and without Eve. QRNG: 200 runs × 100,000 bits per source. Fixed seeds |

## 2. Results (mean of 100 runs, n = 9,000)
| Protocol | Sift rate (no noise) | QBER, no Eve | QBER, Eve only | QBER, 5% noise | QBER, 5% noise + Eve | Eve detection signal |
|---|---|---|---|---|---|---|
| BB84 (ref.) | 50% | 0.0% | 24.9% | 5.0% | 27.5% | QBER rise |
| B92 | 25% | 0.0% | 33.3% | 9.2% | 35.5% | QBER rise |
| E91 | 22.2% (2/9) | 0.0% | 20.8% | 5.0% | 23.7% | QBER rise **and** CHSH drop: \|S\| 2.83 → 1.42 |

**Theory check (all agree within sampling error):**
| Quantity | Theory | Simulated |
|---|---|---|
| B92 ideal sift rate | 1/4 | 0.249 |
| B92 QBER with Eve | 1/3 | 0.333 |
| B92 QBER with noise p | 2p/(1+2p) = 9.09% at p=5% | 9.15% |
| BB84 QBER with Eve | 1/4 | 0.249 |
| E91 \|S\| ideal | 2√2 = 2.828 | 2.826 |
| E91 \|S\| with noise p | 2√2(1−2p) = 2.546 at p=5% | 2.545 |
| E91 QBER with Eve | 0.2083 (derived by hand) | 0.2075 |

## 3. Comparison with BB84
- **Yield:** B92 keeps half as much key as BB84 (25% vs 50%) because only one outcome per qubit is conclusive. E91 keeps 22% but needs entangled pairs.
- **Noise sensitivity (this noise model):** B92 QBER ≈ 2p, double BB84's p. Noise can turn an inconclusive result into a false conclusive one, so the yield rises with noise (25% → 30% at p = 10%) while the key gets worse. B92 is the least noise-tolerant of the three.
- **Eve:** all three expose intercept-resend. B92 shows the largest jump (33% vs 25%), but its noise-only baseline is also higher, so **a B92 threshold must be set against the measured noise floor**.
- **E91 advantage:** the Bell test is a second, independent check. Eve drives \|S\| to about 1.4, far below the classical bound of 2, even though her QBER signature (≈21%) is the weakest of the three. At p ≈ 14.6% (theory) the no-Eve \|S\| drops to 2, so the Bell test stops certifying entanglement before the QBER is large.
- **Separating noise from Eve:** `plots/eve_vs_noise.png` shows the two bands never overlap for noise ≤ 15% (gap ≥ 12 percentage points between the ±1 sd bands in all three protocols). This is a simulation property under the stated noise model, not a claim about real channels.

## 4. QRNG statistical checks (α = 0.01, fraction of 200 runs passing)
| Source | Monobit | Runs | Nibble χ² | Lag-1 serial | Reading |
|---|---|---|---|---|---|
| Ideal | 99% | 99% | 99% | 99% | Matches the expected ≈99%; monobit p-values uniform (KS p = 0.35) |
| Biased (rotation error 0.02 rad, P(1)=0.49) | 0% | 1% | 2% | 98% | Bias caught by three tests; the serial test misses it |
| Correlated (repeat prob 0.02) | 98% | 0% | 7% | 0% | Monobit misses it; runs and serial catch it |
| Biased + von Neumann extractor | 99.5% | 99.5% | 98.5% | 99.5% | Bias removed, at the cost of ~25% of bits (≈25,000 kept from 100,000 raw) |

Takeaway: no single test is enough; each fault is caught by a different test. The von Neumann extractor fixes bias but not correlation. The statistics are on bits the extractor *kept*: mean 99,971 bits from 400,000 raw.

## 5. Limitations (state in the final report)
1. Eve is limited to intercept-resend; no photon-number-splitting, beam-splitting or collective attacks.
2. The noise model is a symmetric flip of Bob's outcome, not physical loss or dark counts. B92's apparent 2p sensitivity comes from this model.
3. QRNG is a simulation using a PRNG. Passing these tests says nothing about physical randomness; the tests are not the full NIST SP 800-22 suite.
4. E91 uses an idealised singlet state and the standard in-plane angles. No detection-loophole modelling.
5. BB84 numbers above come from `bb84_ref.py`; swap in Member 1's module and rerun `experiments.py`.

## 6. Reproduce
```
python3 b92.py; python3 e91.py; python3 qrng.py     # quick sanity prints
python3 experiments.py                               # ~1 min, regenerates data/ and plots/
```
Raw per-run data: `data/protocol_sweeps_raw.csv` (9,600 rows), `data/qrng_raw.csv`.

## 7. Interface for Members 1 and 3
`b92.run_protocol(n, eve, noise, seed)` and `e91.run_protocol(...)` return the agreed dict (`alice_bits, alice_bases, bob_bases, bob_bits, sifted_key_a, sifted_key_b, sifted_len, qber`) plus `sift_rate`, and `chsh_s` for E91. `qrng.generate(n, source, seed)` returns a uint8 array; `qrng.run_suite(bits)` returns the four p-values.
Note: for B92, `alice_bases` is `-1` (no Alice basis), and `bob_bases` is Bob's Z/X choice.
