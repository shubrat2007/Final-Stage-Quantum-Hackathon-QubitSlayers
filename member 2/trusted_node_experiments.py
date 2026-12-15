"""Trusted-node experiments. 100 runs per point, fixed seeds. Writes data/ and plots/."""
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import trusted_node as tn

RUNS, N = 100, 2000
print("BB84 source:", tn.BB84_SOURCE)

# ---- 1. one illustrative run with an encrypted message -------------------------------------
r = tn.run_network(3, N, noise=0.01, seed=1)
msg = "HELLO BOB"
ct = tn.otp(tn.text_to_bits(msg), r["alice_key"])
pt = tn.bits_to_text(tn.otp(ct, r["bob_key"]))
print(f"demo: 3 links, key {r['key_len']} bits, keys match={r['keys_match']}, "
      f"sent {msg!r} -> Bob read {pt!r}; nodes that see the key: {r['nodes_that_see_key']}")

# ---- 2. scenarios, 100 runs each (3 links, 1% noise, ideal EC) ------------------------------
SCEN = {"Honest chain": {}, "Eve on link 2 (100% intercept)": {2: 1.0},
        "Eve on link 2 (30% intercept)": {2: 0.3}}
rows = []
for si, (name, eve_on) in enumerate(SCEN.items()):
    for k in range(RUNS):
        o = tn.run_network(3, N, noise=0.01, eve_on=eve_on, seed=10_000 * (si + 1) + k)
        rows.append(dict(scenario=name, run=k, success=o["success"], aborted_links=str(o["aborted_links"]),
                         **{f"link{i+1}_qber": q for i, q in enumerate(o["link_qber"])},
                         key_len=o.get("key_len", 0), keys_match=o.get("keys_match", False)))
sc = pd.DataFrame(rows); sc.to_csv("data/trusted_node_scenarios_raw.csv", index=False)
ss = sc.groupby("scenario", sort=False).agg(success_rate=("success", "mean"),
        link1_qber=("link1_qber", "mean"), link2_qber=("link2_qber", "mean"), link3_qber=("link3_qber", "mean"),
        keys_match_rate=("keys_match", "mean"), mean_key_len=("key_len", "mean")).reset_index()
ss.round(4).to_csv("data/trusted_node_scenarios_summary.csv", index=False)
print(ss.round(3).to_string(index=False))

# ---- 3. hop-count sweep without error correction: errors accumulate -----------------------
rows = []
for pi, p in enumerate([0.01, 0.03, 0.05]):
    for k in range(1, 7):
        for run in range(RUNS):
            o = tn.run_network(k, N, noise=p, ideal_ec=False, seed=500_000 + 10_000 * pi + 1000 * k + run)
            rows.append(dict(noise=p, links=k, run=run, success=o["success"], e2e_ber=o.get("e2e_ber", np.nan),
                             key_len=o.get("key_len", 0)))
sw = pd.DataFrame(rows); sw.to_csv("data/trusted_node_sweep_raw.csv", index=False)
sg = sw.groupby(["noise", "links"]).agg(e2e_ber=("e2e_ber", "mean"), sd=("e2e_ber", "std"),
        key_len=("key_len", "mean"), success=("success", "mean")).reset_index()
sg["theory"] = (1 - (1 - 2 * sg.noise) ** sg.links) / 2
sg.round(4).to_csv("data/trusted_node_sweep_summary.csv", index=False)
print("max |sim - theory| e2e BER = %.4f" % (sg.e2e_ber - sg.theory).abs().max())

# ideal-EC control: end-to-end error must be exactly 0
ctl_runs = [tn.run_network(k, N, noise=0.05, ideal_ec=True, seed=900_000 + k * 100 + r)
            for k in range(1, 7) for r in range(20)]
ctl = [o["e2e_ber"] for o in ctl_runs if o["success"]]
print("ideal-EC control (5%% noise): %d/%d runs completed (rest aborted on a noisy QBER sample); max e2e BER = %s"
      % (len(ctl), len(ctl_runs), max(ctl)))
assert max(ctl) == 0.0

# ---- plots --------------------------------------------------------------------------------
fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
cols = {0.01: "#2ca02c", 0.03: "#ff7f0e", 0.05: "#d62728"}
for p, c in cols.items():
    d = sg[sg.noise == p]
    ax[0].errorbar(d.links, d.e2e_ber * 100, d.sd * 100, color=c, lw=2, capsize=3, marker="o", label=f"simulated, p={p:.0%}")
    ax[0].plot(d.links, d.theory * 100, "--", color=c, lw=1)
ax[0].plot([], [], "k--", lw=1, label=r"theory $(1-(1-2p)^k)/2$")
ax[0].set(xlabel="number of links k (relays = k-1)", ylabel="end-to-end key error (%)",
          title="Errors accumulate along a chain (no error correction)")
ax[0].legend(fontsize=8); ax[0].grid(alpha=.3)
x = np.arange(3); w = .25
for i, (name, c) in enumerate(zip(ss.scenario, ["#2ca02c", "#d62728", "#ff7f0e"])):
    ax[1].bar(x + (i - 1) * w, [ss.loc[i, f"link{j}_qber"] * 100 for j in (1, 2, 3)], w, label=name, color=c)
ax[1].axhline(11, color="k", ls="--"); ax[1].text(2.45, 11.6, "11% abort", ha="right", fontsize=8)
ax[1].set_xticks(x); ax[1].set_xticklabels(["link 1", "link 2", "link 3"]); ax[1].set_ylabel("measured link QBER (%)")
ax[1].set_title("Where is Eve? Per-link QBER (3 links, 1% noise)"); ax[1].legend(fontsize=8); ax[1].grid(alpha=.3, axis="y")
plt.tight_layout(); plt.savefig("plots/trusted_node.png", dpi=160); plt.close()
