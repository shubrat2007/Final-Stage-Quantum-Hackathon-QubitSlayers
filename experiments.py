"""Repeated-run experiments (100 runs/point, n=9000 qubits or pairs per run).
Writes raw per-run CSVs to data/ and figures to plots/. Fully reproducible (fixed seeds)."""
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import kstest
import bb84_ref, b92, e91, qrng

N, RUNS = 9000, 100
NOISE = np.round(np.arange(0, 0.151, 0.01), 3)
PROTOS = {"BB84": bb84_ref, "B92": b92, "E91": e91}

# ---------------- 1. protocol sweeps --------------------------------------
rows = []
for pi, (name, mod) in enumerate(PROTOS.items()):
    for eve in (False, True):
        for ni, p in enumerate(NOISE):
            for r in range(RUNS):
                seed = 1_000_000 * pi + 100_000 * int(eve) + 1000 * ni + r
                o = mod.run_protocol(N, eve=eve, noise=float(p), seed=seed)
                rows.append(dict(protocol=name, eve=eve, noise=p, run=r, seed=seed, n=N,
                                 sifted_len=o["sifted_len"], sift_rate=o["sift_rate"],
                                 qber=o["qber"], chsh_s=o.get("chsh_s", np.nan)))
df = pd.DataFrame(rows); df.to_csv("data/protocol_sweeps_raw.csv", index=False)
g = df.groupby(["protocol", "eve", "noise"]).agg(
    qber=("qber", "mean"), qber_sd=("qber", "std"), sift=("sift_rate", "mean"),
    sifted_len=("sifted_len", "mean"), S=("chsh_s", lambda x: np.mean(np.abs(x))),
    S_sd=("chsh_s", lambda x: np.std(np.abs(x)))).reset_index()
g.to_csv("data/protocol_sweeps_summary.csv", index=False)

C = {"BB84": "#1f77b4", "B92": "#d62728", "E91": "#2ca02c"}
x = NOISE
th_bb84 = x; th_b92 = 2 * x / (1 + 2 * x)

def band(ax, name, eve, col, ls="-"):
    d = g[(g.protocol == name) & (g.eve == eve)]
    ax.plot(d.noise * 100, d.qber * 100, ls, color=col, label=name + (" + Eve" if eve else ""), lw=2)
    ax.fill_between(d.noise * 100, (d.qber - d.qber_sd) * 100, (d.qber + d.qber_sd) * 100, color=col, alpha=.15)

fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
for nm in PROTOS: band(ax[0], nm, False, C[nm])
ax[0].plot(x * 100, th_bb84 * 100, "k:", lw=1, label="theory BB84/E91: p")
ax[0].plot(x * 100, th_b92 * 100, "k--", lw=1, label="theory B92: 2p/(1+2p)")
ax[0].set(xlabel="channel noise p (%)", ylabel="QBER (%)", title="QBER vs noise (no Eve), mean ± sd of 100 runs")
ax[0].legend(); ax[0].grid(alpha=.3)
for nm in PROTOS:
    d = g[(g.protocol == nm) & (~g.eve)]
    ax[1].plot(d.noise * 100, d.sift * 100, color=C[nm], lw=2, label=nm)
ax[1].set(xlabel="channel noise p (%)", ylabel="sifted fraction of transmitted (%)",
          title="Key yield vs noise (no Eve)"); ax[1].legend(); ax[1].grid(alpha=.3)
plt.tight_layout(); plt.savefig("plots/qber_and_yield_vs_noise.png", dpi=160); plt.close()

# Eve vs noise: separating the two causes
fig, ax = plt.subplots(1, 3, figsize=(15, 4.3), sharey=True)
for a_, nm in zip(ax, PROTOS):
    band(a_, nm, False, C[nm]); band(a_, nm, True, "#444444", "--")
    a_.set(title=nm + ": noise only vs noise + Eve", xlabel="channel noise p (%)"); a_.grid(alpha=.3); a_.legend()
ax[0].set_ylabel("QBER (%)")
plt.tight_layout(); plt.savefig("plots/eve_vs_noise.png", dpi=160); plt.close()

# E91 CHSH
d0, d1 = g[(g.protocol == "E91") & ~g.eve], g[(g.protocol == "E91") & g.eve]
fig, ax = plt.subplots(figsize=(6.5, 4.5))
ax.errorbar(d0.noise * 100, d0.S, d0.S_sd, color=C["E91"], lw=2, capsize=2, label="E91, no Eve")
ax.errorbar(d1.noise * 100, d1.S, d1.S_sd, color="#444", ls="--", lw=2, capsize=2, label="E91, intercept-resend Eve")
ax.plot(x * 100, 2 * np.sqrt(2) * (1 - 2 * x), "k:", lw=1, label=r"theory $2\sqrt{2}(1-2p)$")
ax.axhline(2, color="r", lw=1); ax.text(0.2, 2.04, "classical bound |S| = 2", color="r", fontsize=9)
ax.axhline(2 * np.sqrt(2), color="gray", lw=.8); ax.text(0.2, 2.86, r"Tsirelson $2\sqrt{2}$", color="gray", fontsize=9)
ax.set(xlabel="channel noise p (%)", ylabel="|S| (CHSH)", title="E91 Bell test", ylim=(0.5, 3.1)); ax.legend(loc="lower left"); ax.grid(alpha=.3)
plt.tight_layout(); plt.savefig("plots/e91_chsh.png", dpi=160); plt.close()

# ---------------- 2. QRNG --------------------------------------------------
QR, QN, ALPHA = 200, 100_000, 0.01
cfgs = {"ideal": ("ideal", {}), "biased (rot. err 0.02 rad)": ("biased", {"err": 0.02}),
        "correlated (rho=0.02)": ("correlated", {"rho": 0.02}),
        "biased + von Neumann": ("biased", {"err": 0.02})}
q = []
for ci, (label, (src, kw)) in enumerate(cfgs.items()):
    for r in range(QR):
        bits = qrng.generate(QN * 4 if "Neumann" in label else QN, src, seed=ci * 10_000 + r, **kw)
        if "Neumann" in label: bits = qrng.von_neumann(bits)
        res = qrng.run_suite(bits); res.update(source=label, run=r, nbits=len(bits), ones=float(bits.mean())); q.append(res)
qd = pd.DataFrame(q); qd.to_csv("data/qrng_raw.csv", index=False)
tests = list(qrng.TESTS)
summ = qd.groupby("source")[tests].agg(lambda s: (s >= ALPHA).mean()).reindex(cfgs.keys())
summ["mean_bits"] = qd.groupby("source").nbits.mean().reindex(cfgs.keys()).round(0)
summ["mean_P(1)"] = qd.groupby("source").ones.mean().reindex(cfgs.keys()).round(4)
summ["KS_uniformity_p(monobit)"] = [kstest(qd[qd.source == s].monobit, "uniform").pvalue for s in cfgs]
summ.round(3).to_csv("data/qrng_summary.csv")
print(summ.round(3).to_string())

fig, ax = plt.subplots(figsize=(8.5, 4.3)); w = .2
cols = ["#2ca02c", "#d62728", "#ff7f0e", "#1f77b4"]
for i, (s, c) in enumerate(zip(cfgs, cols)):
    ax.bar(np.arange(4) + (i - 1.5) * w, [summ.loc[s, t] * 100 for t in tests], w, label=s, color=c)
ax.axhline(99, color="k", ls=":", lw=1); ax.text(3.45, 99.5, "expected ≈99%", ha="right", fontsize=8)
ax.set_xticks(range(4)); ax.set_xticklabels(tests); ax.set_ylabel("runs passing (%) at α = 0.01")
ax.set_title("QRNG statistical tests (200 runs × 100k bits)"); ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=4); ax.set_ylim(0, 108)
plt.tight_layout(); plt.savefig("plots/qrng_pass_rates.png", dpi=160); plt.close()

# ---------------- 3. headline numbers for the report ---------------------
h = g[g.noise.isin([0.0, 0.05])].round(4)
h.to_csv("data/headline_numbers.csv", index=False)
print(h.to_string())
