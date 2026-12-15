# Trusted-node network (fixed requirement)

**Output type: SIMULATION.** Chain Alice – R1 – … – Bob. Each link runs its own BB84 (Member 1's `bb84_simulation.py` via `bb84_adapter.py`). Code: `trusted_node.py`, `trusted_node_experiments.py`. Python 3.13, NumPy 2.5.3. 100 runs per point, 2,000 qubits per link, fixed seeds.

## How key forwarding works
1. Each link i makes a BB84 key K_i. A random 10% sample is compared publicly (QBER check) and discarded; the link **aborts if the sample QBER > 11%**.
2. End-to-end key **E = K_1** (shared by Alice and R1).
3. R1 sends **E ⊕ K_2** over the public channel; R2 XORs with its copy of K_2 and recovers E. R2 then sends E ⊕ K_3 onward, and so on. Bob recovers E from the last message.
4. E is used as a one-time pad. Demo: "HELLO BOB" encrypted by Alice and decrypted by Bob from the 865-bit key.

## Assumptions (state these in the final report)
| Assumption | Detail |
|---|---|
| **Trusted relays** | Every relay sees E in the clear. One dishonest relay exposes the end-to-end key. This is the defining weakness of trusted-node networks. |
| Error correction | `ideal_ec=True`: receiver's link key is set equal to the sender's (perfect reconciliation). `ideal_ec=False`: raw errors kept, used for the accumulation study. |
| Not modelled | Authentication of the classical channel, privacy amplification, photon loss, real error-correcting codes, relay-to-relay latency |
| Attack | Intercept-resend on one chosen link |
| Noise | Bob's outcome flipped with probability p, as in the rest of the project |

## Results
**Scenarios (3 links, 1% noise, ideal error correction):**
| Scenario | Runs completing | Link 1 QBER | Link 2 QBER | Link 3 QBER | Mean key length |
|---|---|---|---|---|---|
| Honest chain | 100% | 1.0% | 1.1% | 1.0% | 882 bits |
| Eve on link 2, 100% intercept | **0%** (all aborted) | 1.2% | **25.3%** | 1.1% | n/a |
| Eve on link 2, 30% intercept | 86% | 0.9% | 8.4% | 0.9% | 758 bits |

- Full interception is detected every time, and the QBER spike **shows which link is attacked**.
- **A weak Eve slips through:** at 30% interception the link QBER (8.4%) is mostly below the 11% limit, so 86% of runs accept a key that is partly known to Eve. Only 14% abort, by chance. Closing this gap needs privacy amplification, which is not modelled. Don't claim the network is secure against partial eavesdropping.

**Errors accumulate (no error correction):** end-to-end key error follows (1 − (1 − 2p)^k)/2 for k links. Simulated vs theory differ by at most 0.18 percentage points over 18 points. Examples: p = 5%: 5.1% (1 link), 13.7% (3 links), 23.4% (6 links). With ideal error correction the end-to-end error is exactly 0 (120-run control; 5 runs aborted on a noisy 90-bit QBER sample, as expected at 5% noise).

Figure: `plots/trusted_node.png`. Data: `data/trusted_node_*.csv` (raw and summary).

## Limitations
- The 10% QBER sample is small (~90 bits), so false aborts happen at high noise (at 5% noise and 6 links, 95% of runs completed).
- Single-chain topology only, no routing or multi-path.
- Results are for the idealised BB84 model, not hardware.
