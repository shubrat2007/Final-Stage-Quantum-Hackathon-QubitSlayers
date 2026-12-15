# %% [markdown]
# # Publication-Grade BB84 Quantum Key Distribution Simulation

# %% Imports
import json
import os
import platform
from datetime import datetime, timezone
from typing import Dict, Iterable, Optional

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


# %% Core BB84 Protocol Engine
def bits_to_binary(bits: Iterable[int]) -> str:
    """Convert an iterable of 0/1 values to a binary string."""
    return "".join(str(int(bit)) for bit in bits)


def bits_to_hex(bits: Iterable[int]) -> str:
    """Convert an iterable of 0/1 values to a hexadecimal string."""
    bit_string = bits_to_binary(bits)
    if not bit_string:
        return "0"
    return format(int(bit_string, 2), "X")


def run_bb84_trial(
    n_qubits: int = 1000,
    eve_prob: float = 0.0,
    noise_prob: float = 0.0,
    seed: Optional[int] = None,
) -> Dict[str, object]:
    """
    Run one idealized, software-simulated BB84 trial.

    Basis encoding is Z=0 and X=1. Eve and Bob return exact values for
    basis-matched incoming states and uniformly random values for mismatches.
    Eve's measurement collapses and regenerates the incoming state; channel
    noise is then applied as an independent stochastic bit flip.
    """
    if not isinstance(n_qubits, int) or n_qubits < 1:
        raise ValueError("n_qubits must be a positive integer.")
    if not 0.0 <= eve_prob <= 1.0:
        raise ValueError("eve_prob must be in [0.0, 1.0].")
    if not 0.0 <= noise_prob <= 1.0:
        raise ValueError("noise_prob must be in [0.0, 1.0].")

    rng = np.random.default_rng(seed)

    alice_bits = rng.integers(0, 2, size=n_qubits, dtype=np.int8)
    alice_bases = rng.integers(0, 2, size=n_qubits, dtype=np.int8)

    eve_activity = rng.random(n_qubits) < eve_prob
    eve_bases = np.full(n_qubits, -1, dtype=np.int8)
    eve_bits = np.full(n_qubits, -1, dtype=np.int8)

    incoming_bits = alice_bits.copy()
    incoming_bases = alice_bases.copy()

    for index in np.flatnonzero(eve_activity):
        eve_basis = int(rng.integers(0, 2))
        eve_bases[index] = eve_basis
        if eve_basis == alice_bases[index]:
            eve_bit = int(alice_bits[index])
        else:
            eve_bit = int(rng.integers(0, 2))
        eve_bits[index] = eve_bit
        incoming_bits[index] = eve_bit
        incoming_bases[index] = eve_basis

    noise_flips = rng.random(n_qubits) < noise_prob
    incoming_bits[noise_flips] ^= 1

    bob_bases = rng.integers(0, 2, size=n_qubits, dtype=np.int8)
    bob_bits = np.empty(n_qubits, dtype=np.int8)
    for index in range(n_qubits):
        if bob_bases[index] == incoming_bases[index]:
            bob_bits[index] = incoming_bits[index]
        else:
            bob_bits[index] = int(rng.integers(0, 2))

    basis_match_mask = alice_bases == bob_bases
    alice_sifted_key = alice_bits[basis_match_mask]
    bob_sifted_key = bob_bits[basis_match_mask]
    error_mask = alice_sifted_key != bob_sifted_key

    sifted_key_length = int(alice_sifted_key.size)
    error_indices = np.flatnonzero(basis_match_mask)[error_mask]
    qber = float(error_mask.mean()) if sifted_key_length else 0.0
    security_verdict = "ABORT" if qber > 0.11 else "SECURE"

    return {
        "n_qubits": int(n_qubits),
        "eve_prob": float(eve_prob),
        "noise_prob": float(noise_prob),
        "seed": seed,
        "alice_bits": alice_bits,
        "alice_bases": alice_bases,
        "eve_activity": eve_activity,
        "eve_bases": eve_bases,
        "eve_bits": eve_bits,
        "bob_bases": bob_bases,
        "bob_bits": bob_bits,
        "basis_match_mask": basis_match_mask,
        "alice_sifted_key": alice_sifted_key,
        "bob_sifted_key": bob_sifted_key,
        "qber": qber,
        "qber_percent": qber * 100.0,
        "error_mask": error_mask,
        "error_indices": error_indices,
        "sifted_key_length": sifted_key_length,
        "sifted_key_efficiency": sifted_key_length / n_qubits,
        "security_verdict": security_verdict,
    }


# %% Trace and Monte Carlo Helpers
def run_monte_carlo(
    experiment: str,
    eve_prob: float,
    noise_prob: float,
    n_trials: int = 50,
    n_qubits: int = 1000,
    seed_start: int = 1000,
) -> Dict[str, object]:
    """Run independent trials and summarize QBER and sifted-key length."""
    qbers = np.empty(n_trials, dtype=float)
    sifted_lengths = np.empty(n_trials, dtype=int)

    for trial in range(n_trials):
        result = run_bb84_trial(
            n_qubits=n_qubits,
            eve_prob=eve_prob,
            noise_prob=noise_prob,
            seed=seed_start + trial,
        )
        qbers[trial] = result["qber"]
        sifted_lengths[trial] = result["sifted_key_length"]

    return {
        "experiment": experiment,
        "eve_prob": float(eve_prob),
        "noise_prob": float(noise_prob),
        "n_trials": int(n_trials),
        "n_qubits": int(n_qubits),
        "mean_qber": float(qbers.mean()),
        "std_qber": float(qbers.std(ddof=1)) if n_trials > 1 else 0.0,
        "mean_sifted_key_length": float(sifted_lengths.mean()),
        "sifted_key_efficiency": float(sifted_lengths.mean() / n_qubits),
    }


def build_trace_table(result: Dict[str, object]) -> pd.DataFrame:
    """Build a qubit-by-qubit protocol trace."""
    basis_names = np.array(["Z", "X"])
    alice_bases = result["alice_bases"]
    bob_bases = result["bob_bases"]
    basis_matches = result["basis_match_mask"]
    sifted_positions = np.flatnonzero(basis_matches)
    alice_sifted = result["alice_sifted_key"]
    bob_sifted = result["bob_sifted_key"]
    sifted_lookup = {
        int(position): f"{int(alice_sifted[j])}/{int(bob_sifted[j])}"
        for j, position in enumerate(sifted_positions)
    }
    error_indices = set(int(index) for index in result["error_indices"])

    eve_basis_text = [
        "-" if int(basis) < 0 else basis_names[int(basis)]
        for basis in result["eve_bases"]
    ]
    eve_bit_text = [
        "-" if int(bit) < 0 else str(int(bit))
        for bit in result["eve_bits"]
    ]

    return pd.DataFrame({
        "Qubit #": np.arange(1, result["n_qubits"] + 1),
        "Alice Bit": result["alice_bits"],
        "Alice Basis": basis_names[np.asarray(alice_bases, dtype=int)],
        "Eve Basis": eve_basis_text,
        "Eve Bit": eve_bit_text,
        "Bob Basis": basis_names[np.asarray(bob_bases, dtype=int)],
        "Bob Bit": result["bob_bits"],
        "Basis Match": np.where(basis_matches, "Yes", "No"),
        "Sifted Bit (A/B)": [
            sifted_lookup.get(index, "-")
            for index in range(result["n_qubits"])
        ],
        "Error?": [
            "Yes" if index in error_indices else "No"
            for index in range(result["n_qubits"])
        ],
    })


def print_trace(label: str, result: Dict[str, object]) -> None:
    """Print a protocol trace and exact key/QBER summary."""
    print(f"\n{label}")
    print(build_trace_table(result).to_string(index=False))
    print(f"Raw Key Length: {result['n_qubits']}")
    print(f"Sifted Key Length: {result['sifted_key_length']}")
    print(
        "Sifted Key (Alice): "
        f"{bits_to_binary(result['alice_sifted_key'])}"
    )
    print(f"QBER: {result['qber_percent']:.2f}%")
    print(f"Security Status: {result['security_verdict']}")


# %% Monte Carlo Sweep and Validation
def run_experiment_suite() -> tuple[
    pd.DataFrame,
    list[Dict[str, object]],
    list[Dict[str, object]],
    list[Dict[str, object]],
    Dict[str, object],
    list[Dict[str, object]],
]:
    """Run the baseline, Eve, noise, combined, and benchmark experiments."""
    n_trials = 50
    n_qubits = 1000
    summary_rows = []

    baseline = run_monte_carlo(
        "A - Baseline", 0.0, 0.0,
        n_trials=n_trials, n_qubits=n_qubits, seed_start=2000,
    )
    summary_rows.append(baseline)

    eve_sweep = []
    eve_values = np.round(np.arange(0.0, 1.0001, 0.1), 1)
    for setting_index, eve_prob in enumerate(eve_values):
        row = run_monte_carlo(
            "B - Eve Sweep", float(eve_prob), 0.0,
            n_trials=n_trials, n_qubits=n_qubits,
            seed_start=3000 + setting_index * 1000,
        )
        summary_rows.append(row)
        eve_sweep.append(row)

    noise_sweep = []
    noise_values = np.round(np.arange(0.0, 0.3001, 0.05), 2)
    for setting_index, noise_prob in enumerate(noise_values):
        row = run_monte_carlo(
            "C - Channel Noise Sweep", 0.0, float(noise_prob),
            n_trials=n_trials, n_qubits=n_qubits,
            seed_start=5000 + setting_index * 1000,
        )
        summary_rows.append(row)
        noise_sweep.append(row)

    combined_sweep = []
    for setting_index, eve_prob in enumerate(eve_values):
        row = run_monte_carlo(
            "D - Eve + 5% Noise", float(eve_prob), 0.05,
            n_trials=n_trials, n_qubits=n_qubits,
            seed_start=7000 + setting_index * 1000,
        )
        summary_rows.append(row)
        combined_sweep.append(row)

    benchmark_results = [
        run_monte_carlo(
            "Ideal", 0.0, 0.0,
            n_trials=n_trials, n_qubits=n_qubits, seed_start=9000,
        ),
        run_monte_carlo(
            "5% Noise Only", 0.0, 0.05,
            n_trials=n_trials, n_qubits=n_qubits, seed_start=9100,
        ),
        run_monte_carlo(
            "50% Eve", 0.5, 0.0,
            n_trials=n_trials, n_qubits=n_qubits, seed_start=9200,
        ),
        run_monte_carlo(
            "100% Eve", 1.0, 0.0,
            n_trials=n_trials, n_qubits=n_qubits, seed_start=9300,
        ),
    ]

    return (
        pd.DataFrame(summary_rows),
        eve_sweep,
        noise_sweep,
        combined_sweep,
        baseline,
        benchmark_results,
    )


def validate_results(
    summary_df: pd.DataFrame,
    baseline: Dict[str, object],
    eve_sweep: list[Dict[str, object]],
) -> list[tuple[str, bool, float]]:
    """Build pass/fail checks and measured values."""
    full_eve = next(
        row for row in eve_sweep
        if abs(row["eve_prob"] - 1.0) < 1e-12
    )
    mean_sifted_ratio = float(
        summary_df["sifted_key_efficiency"].mean()
    )
    checks = [
        (
            "Sifted key ratio approximately 50% (tolerance +/-5%)",
            abs(mean_sifted_ratio - 0.50) <= 0.05,
            mean_sifted_ratio,
        ),
        (
            "Ideal baseline mean QBER equals 0%",
            abs(baseline["mean_qber"]) <= 1e-12,
            float(baseline["mean_qber"]),
        ),
        (
            "Full Eve mean QBER approximately 25% (tolerance +/-2%)",
            abs(full_eve["mean_qber"] - 0.25) <= 0.02,
            float(full_eve["mean_qber"]),
        ),
    ]
    print("\nAutomated Reference Validation")
    for label, passed, measured in checks:
        status = "PASS" if passed else "FAIL"
        print(f"[{status}] {label}: measured {measured * 100:.3f}%")
    if not all(passed for _, passed, _ in checks):
        raise AssertionError("One or more BB84 reference validations failed.")
    return checks


# %% Publication Visualizations
def create_visualizations(
    eve_sweep: list[Dict[str, object]],
    noise_sweep: list[Dict[str, object]],
    combined_sweep: list[Dict[str, object]],
    benchmark_results: list[Dict[str, object]],
    output_dir: str,
) -> None:
    """Create, save at 300 DPI, and display both publication figures."""
    eve_x = np.array([row["eve_prob"] for row in eve_sweep])
    eve_mean = np.array([row["mean_qber"] for row in eve_sweep]) * 100.0
    eve_std = np.array([row["std_qber"] for row in eve_sweep]) * 100.0

    fig1, ax1 = plt.subplots(figsize=(9, 6), constrained_layout=True)
    ax1.plot(eve_x * 100.0, eve_mean, marker="o", linewidth=2.0,
             label="Mean measured QBER")
    ax1.fill_between(
        eve_x * 100.0,
        np.maximum(eve_mean - eve_std, 0.0),
        eve_mean + eve_std,
        alpha=0.25,
        label=r"$\pm 1\sigma$",
    )
    ax1.plot(
        eve_x * 100.0, 25.0 * eve_x,
        linestyle="--", linewidth=2.0, color="black",
        label=r"Theory: $0.25 p_{\mathrm{eve}}$",
    )
    ax1.axhspan(0.0, 11.0, color="green", alpha=0.08)
    ax1.axhspan(11.0, 28.0, color="red", alpha=0.08)
    ax1.axhline(
        11.0, color="red", linestyle="--", linewidth=2.0,
        label="11% Security Abort Threshold",
    )
    ax1.text(2.0, 5.0, "Safe Key Generation Zone",
             color="darkgreen", fontweight="bold")
    ax1.text(58.0, 17.5, "Eavesdropper Detected / Abort Zone",
             color="darkred", fontweight="bold")
    ax1.set(
        xlabel="Eve Interception Rate (%)",
        ylabel="Mean QBER (%)",
        title="BB84 Intercept-Resend Eve Attack",
        xlim=(-2.0, 102.0),
        ylim=(0.0, 28.0),
    )
    ax1.grid(True, alpha=0.25)
    ax1.legend(loc="upper left")
    fig1.savefig(
        os.path.join(output_dir, "bb84_qber_vs_eve.png"),
        dpi=300, bbox_inches="tight",
    )

    fig2, (ax_left, ax_right) = plt.subplots(
        1, 2, figsize=(13, 5.5), constrained_layout=True
    )

    noise_x = np.array([row["noise_prob"] for row in noise_sweep]) * 100.0
    noise_mean = np.array([row["mean_qber"] for row in noise_sweep]) * 100.0
    noise_std = np.array([row["std_qber"] for row in noise_sweep]) * 100.0
    combined_x = np.array(
        [row["eve_prob"] for row in combined_sweep]
    ) * 100.0
    combined_mean = np.array(
        [row["mean_qber"] for row in combined_sweep]
    ) * 100.0
    combined_std = np.array(
        [row["std_qber"] for row in combined_sweep]
    ) * 100.0

    ax_left.plot(noise_x, noise_mean, marker="o", linewidth=2.0,
                 label="Pure channel noise")
    ax_left.fill_between(
        noise_x, np.maximum(noise_mean - noise_std, 0.0),
        noise_mean + noise_std, alpha=0.18,
    )
    ax_left.plot(eve_x * 100.0, eve_mean, marker="s", linewidth=2.0,
                 label="Intercept-resend Eve")
    ax_left.fill_between(
        eve_x * 100.0, np.maximum(eve_mean - eve_std, 0.0),
        eve_mean + eve_std, alpha=0.18,
    )
    ax_left.plot(combined_x, combined_mean, marker="^", linewidth=2.0,
                 label="Combined: 5% noise + Eve")
    ax_left.fill_between(
        combined_x, np.maximum(combined_mean - combined_std, 0.0),
        combined_mean + combined_std, alpha=0.18,
    )
    ax_left.axhline(11.0, color="red", linestyle="--", linewidth=1.5)
    ax_left.set(
        xlabel="Noise Probability / Eve Interception Rate (%)",
        ylabel="Mean QBER (%)",
        title="Noise, Eve, and Combined QBER",
    )
    ax_left.grid(True, alpha=0.25)
    ax_left.legend(fontsize=8)

    benchmark_labels = [
        row["experiment"] for row in benchmark_results
    ]
    benchmark_means = np.array([
        row["mean_qber"] for row in benchmark_results
    ]) * 100.0
    benchmark_stds = np.array([
        row["std_qber"] for row in benchmark_results
    ]) * 100.0
    bars = ax_right.bar(
        benchmark_labels,
        benchmark_means,
        yerr=benchmark_stds,
        capsize=5,
        color=["#4CAF50", "#FFC107", "#FF9800", "#F44336"],
        alpha=0.90,
    )
    ax_right.axhline(11.0, color="red", linestyle="--", linewidth=1.5)
    ax_right.set(
        ylabel="Mean QBER (%)",
        title="BB84 Benchmark Scenarios",
    )
    ax_right.tick_params(axis="x", rotation=20)
    ax_right.grid(True, axis="y", alpha=0.25)
    for bar, mean in zip(bars, benchmark_means):
        ax_right.text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height() + 0.6,
            f"{mean:.2f}%",
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="bold",
        )
    ax_right.set_ylim(
        0.0, max(28.0, float(benchmark_means.max()) + 6.0)
    )
    fig2.savefig(
        os.path.join(output_dir, "bb84_noise_vs_eve_comparison.png"),
        dpi=300, bbox_inches="tight",
    )
    plt.show()


# %% Evidence Export and Markdown Summary
def key_metadata(result: Dict[str, object]) -> Dict[str, object]:
    """Convert a sample trial into JSON-safe key metadata."""
    raw_bits = result["alice_bits"]
    sifted_bits = result["alice_sifted_key"]
    return {
        "seed": result["seed"],
        "eve_prob": result["eve_prob"],
        "noise_prob": result["noise_prob"],
        "raw_key_binary": bits_to_binary(raw_bits),
        "raw_key_hex": bits_to_hex(raw_bits),
        "sifted_key_binary": bits_to_binary(sifted_bits),
        "sifted_key_hex": bits_to_hex(sifted_bits),
        "raw_key_length": result["n_qubits"],
        "sifted_key_length": result["sifted_key_length"],
        "qber_percent": round(float(result["qber_percent"]), 6),
        "security_verdict": result["security_verdict"],
    }


def write_evidence_pack(
    summary_df: pd.DataFrame,
    ideal_trace: Dict[str, object],
    eve_trace: Dict[str, object],
    output_dir: str,
) -> None:
    """Write the CSV and JSON evidence files."""
    summary_df.to_csv(
        os.path.join(output_dir, "qber_sweep_results.csv"),
        index=False,
    )
    metadata = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": platform.python_version(),
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "matplotlib_version": plt.matplotlib.__version__,
        "simulation_label":
            "Software Simulation — Idealized Single-Photon Model",
        "trial_counts": {
            "trials_per_setting": 50,
            "sweep_qubits_per_trial": 1000,
            "trace_qubits_per_sample": 20,
        },
        "sample_keys": {
            "ideal_baseline": key_metadata(ideal_trace),
            "active_eve": key_metadata(eve_trace),
        },
        "simplifying_assumptions": [
            "Ideal single-photon source",
            "No detector dark counts",
            "No photon-number splitting attack",
            "Lossless fiber",
            "Authenticated classical channel",
            "Perfect state preparation and measurement",
            "No basis or detector efficiency mismatch",
            "BB84 threshold decision uses only sifted-bit QBER",
        ],
    }
    with open(
        os.path.join(output_dir, "sample_keys_and_metadata.json"),
        "w",
        encoding="utf-8",
    ) as handle:
        json.dump(metadata, handle, indent=2, ensure_ascii=False)


def markdown_summary(
    baseline: Dict[str, object],
    eve_sweep: list[Dict[str, object]],
    summary_df: pd.DataFrame,
    checks: list[tuple[str, bool, float]],
) -> str:
    """Generate a copy-paste-ready Markdown report summary."""
    full_eve = next(
        row for row in eve_sweep
        if abs(row["eve_prob"] - 1.0) < 1e-12
    )
    validation_lines = "\n".join(
        f"- {'[PASS]' if passed else '[FAIL]'} {label}: "
        f"measured {measured * 100:.3f}%"
        for label, passed, measured in checks
    )
    mean_sifted_ratio = float(
        summary_df["sifted_key_efficiency"].mean()
    )
    return "\n".join([
        "# BB84 Simulation Summary",
        "",
        f"- **Ideal baseline mean QBER:** "
        f"{baseline['mean_qber'] * 100:.3f}% "
        f"(+/-{baseline['std_qber'] * 100:.3f}% 1-sigma)",
        "- **Full intercept-resend Eve mean QBER:** "
        f"{full_eve['mean_qber'] * 100:.3f}% "
        f"(+/-{full_eve['std_qber'] * 100:.3f}% 1-sigma)",
        "- **Mean sifted-key ratio across sweep settings:** "
        f"{mean_sifted_ratio * 100:.2f}% (target: 50 +/- 5%)",
        "",
        "## Automated validation",
        validation_lines,
        "",
        "## Assumptions",
        "- Ideal single-photon source",
        "- No detector dark counts",
        "- No photon-number splitting attack",
        "- Lossless fiber",
        "- Authenticated classical channel",
    ])


# %% Main Entry Point
def main() -> None:
    """Run demonstrations, sweeps, validations, plots, and evidence export."""
    ideal_trace = run_bb84_trial(
        n_qubits=20, eve_prob=0.0, noise_prob=0.0, seed=42
    )
    eve_trace = run_bb84_trial(
        n_qubits=20, eve_prob=1.0, noise_prob=0.0, seed=42
    )
    print_trace(
        "(A) Ideal Baseline - Eve 0%, Noise 0%", ideal_trace
    )
    print_trace(
        "(B) Active Eve - Eve 100%, Noise 0%", eve_trace
    )

    (
        summary_df,
        eve_sweep,
        noise_sweep,
        combined_sweep,
        baseline,
        benchmark_results,
    ) = run_experiment_suite()

    checks = validate_results(summary_df, baseline, eve_sweep)

    output_dir = os.path.join(os.getcwd(), "outputs")
    os.makedirs(output_dir, exist_ok=True)
    write_evidence_pack(
        summary_df, ideal_trace, eve_trace, output_dir
    )
    create_visualizations(
        eve_sweep,
        noise_sweep,
        combined_sweep,
        benchmark_results,
        output_dir,
    )

    print("\n" + markdown_summary(
        baseline, eve_sweep, summary_df, checks
    ))
    print("\nEvidence files written to ./outputs/")
    print("  - bb84_qber_vs_eve.png")
    print("  - bb84_noise_vs_eve_comparison.png")
    print("  - qber_sweep_results.csv")
    print("  - sample_keys_and_metadata.json")


if __name__ == "__main__":
    main()
