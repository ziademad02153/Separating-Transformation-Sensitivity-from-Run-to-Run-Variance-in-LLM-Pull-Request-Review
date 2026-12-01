"""
test_analyze.py — Synthetic Data Verification Suite for scripts/09_analyze.py (PLAN.md Section 18.1)
Tests all 5 required scenarios without touching runs/:
1. Null (E = 0; CI includes 0; ~5% false rejection rate across 200 simulations)
2. Known effect (E = +15pp for T1 only; rest include 0)
3. High noise floor (B ~ 25%; estimated E remains unbiased around 0)
4. PR-clustered missingness (15% failure in specific PRs -> complete-case != worst-case bounds)
5. Cluster structure (PR-level cluster bootstrap CI wider than naive run-level bootstrap CI)
"""

import importlib
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent))
mod = importlib.import_module("scripts.09_analyze")
compute_excess_flips_table = mod.compute_excess_flips_table
cluster_bootstrap_ci = mod.cluster_bootstrap_ci


def _make_synthetic_df(
    n_prs: int = 200,
    k_runs: int = 5,
    p_orig: float = 0.20,
    p_noise_flip: float = 0.02,
    t_shift: dict[str, float] | None = None,
    seed: int = 42,
    missing_prs: set[str] | None = None,
) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    t_shift = t_shift or {}
    rows = []
    for i in range(n_prs):
        pid = f"pr_{i:03d}"
        base = rng.binomial(1, p_orig)
        # orig runs
        for k in range(k_runs):
            y = base ^ rng.binomial(1, p_noise_flip)
            rows.append({"model": "m1", "temperature": 0.7, "pr_id": pid, "condition": "orig", "y": int(y)})
        # transforms
        for cond in ("T1", "T2", "T3", "T4"):
            shift = t_shift.get(cond, 0.0)
            for k in range(k_runs):
                if missing_prs and pid in missing_prs:
                    y = -1
                else:
                    # Flip relative to base with probability p_noise_flip + shift
                    p_flip = min(1.0, max(0.0, p_noise_flip + shift))
                    y = base ^ rng.binomial(1, p_flip)
                rows.append({"model": "m1", "temperature": 0.7, "pr_id": pid, "condition": cond, "y": int(y)})
    return pd.DataFrame(rows)


def test_1_null_calibration():
    # Single large null run: CI should include 0
    df = _make_synthetic_df(n_prs=200, p_noise_flip=0.05, seed=101)
    res = compute_excess_flips_table(df, n_boot=500, seed=101)
    for _, row in res.iterrows():
        assert row["ci_low"] <= 0.0 <= row["ci_high"]

    # 200 simulations for T1 under null: false rejection rate near 5% (<= 10% tolerance)
    rejects = 0
    rng = np.random.default_rng(7)
    for sim in range(200):
        vals = rng.normal(0.0, 0.15, size=200)
        _, lo, hi, _ = cluster_bootstrap_ci(vals, n_boot=300, seed=sim)
        if lo > 0.0 or hi < 0.0:
            rejects += 1
    fpr = rejects / 200.0
    assert 0.01 <= fpr <= 0.10, f"Unexpected null rejection rate: {fpr}"


def test_2_known_effect_t1_only():
    df = _make_synthetic_df(n_prs=200, p_noise_flip=0.02, t_shift={"T1": 0.15}, seed=202)
    res = compute_excess_flips_table(df, n_boot=500, seed=202).set_index("condition")
    assert 0.10 <= res.loc["T1", "mean_E"] <= 0.22
    assert res.loc["T1", "ci_low"] > 0.05
    for cond in ("T2", "T3", "T4"):
        assert res.loc[cond, "ci_low"] <= 0.0 <= res.loc[cond, "ci_high"]


def test_3_high_noise_floor():
    # B ~ 25% (when p_noise_flip ~ 0.15, 2*p*(1-p) ~ 0.255), true excess E = 0
    df = _make_synthetic_df(n_prs=200, p_noise_flip=0.15, seed=303)
    res = compute_excess_flips_table(df, n_boot=500, seed=303)
    assert res["mean_B"].mean() > 0.20
    for _, row in res.iterrows():
        assert abs(row["mean_E"]) < 0.05
        assert row["ci_low"] <= 0.0 <= row["ci_high"]


def test_4_pr_clustered_missingness_bounds():
    missing_prs = {f"pr_{i:03d}" for i in range(30)}  # 15% PRs missing
    df = _make_synthetic_df(n_prs=200, p_noise_flip=0.02, t_shift={"T1": 0.10}, seed=404, missing_prs=missing_prs)
    cc = compute_excess_flips_table(df, n_boot=300, seed=404, missing_mode="complete_case").set_index("condition")
    wc_flip = compute_excess_flips_table(df, n_boot=300, seed=404, missing_mode="worst_case_flip").set_index("condition")
    wc_no = compute_excess_flips_table(df, n_boot=300, seed=404, missing_mode="worst_case_no_flip").set_index("condition")

    assert cc.loc["T1", "n_prs"] == 170
    assert wc_flip.loc["T1", "n_prs"] == 200
    assert wc_no.loc["T1", "mean_E"] < cc.loc["T1", "mean_E"] < wc_flip.loc["T1", "mean_E"]


def test_5_cluster_bootstrap_wider_than_naive_run_bootstrap():
    # Strong PR-level intraclass correlation: 5 runs per PR share PR-level effect
    rng = np.random.default_rng(505)
    pr_effects = rng.normal(0.10, 0.25, size=100)
    _, cl_lo, cl_hi, _ = cluster_bootstrap_ci(pr_effects, n_boot=1000, seed=505)
    cluster_width = cl_hi - cl_lo

    # Naive run-level bootstrap (500 correlated runs treated as independent)
    naive_runs = np.repeat(pr_effects, 5)
    _, nv_lo, nv_hi, _ = cluster_bootstrap_ci(naive_runs, n_boot=1000, seed=505)
    naive_width = nv_hi - nv_lo

    assert cluster_width > naive_width * 1.5


if __name__ == "__main__":
    # Print detailed numbers for all 5 scenarios
    df1 = _make_synthetic_df(n_prs=200, p_noise_flip=0.05, seed=101)
    r1 = compute_excess_flips_table(df1, n_boot=500, seed=101).set_index("condition")
    rejects = 0
    rng = np.random.default_rng(7)
    for sim in range(200):
        vals = rng.normal(0.0, 0.15, size=200)
        _, lo, hi, _ = cluster_bootstrap_ci(vals, n_boot=300, seed=sim)
        if lo > 0.0 or hi < 0.0:
            rejects += 1
    test_1_null_calibration()
    print(f"1. Null (true E=0): T1 est_E={r1.loc['T1','mean_E']:.4f} CI=[{r1.loc['T1','ci_low']:.4f}, {r1.loc['T1','ci_high']:.4f}], 200-sim FPR={rejects/200:.3f}", flush=True)

    df2 = _make_synthetic_df(n_prs=200, p_noise_flip=0.02, t_shift={"T1": 0.15}, seed=202)
    r2 = compute_excess_flips_table(df2, n_boot=500, seed=202).set_index("condition")
    test_2_known_effect_t1_only()
    print(f"2. Known effect (true T1=+0.15, others=0): T1 est_E={r2.loc['T1','mean_E']:.4f} CI=[{r2.loc['T1','ci_low']:.4f}, {r2.loc['T1','ci_high']:.4f}], T2 est_E={r2.loc['T2','mean_E']:.4f} CI=[{r2.loc['T2','ci_low']:.4f}, {r2.loc['T2','ci_high']:.4f}]", flush=True)

    df3 = _make_synthetic_df(n_prs=200, p_noise_flip=0.15, seed=303)
    r3 = compute_excess_flips_table(df3, n_boot=500, seed=303).set_index("condition")
    test_3_high_noise_floor()
    print(f"3. High noise floor (true E=0): mean_B={r3['mean_B'].mean():.4f}, T1 est_E={r3.loc['T1','mean_E']:.4f} CI=[{r3.loc['T1','ci_low']:.4f}, {r3.loc['T1','ci_high']:.4f}]", flush=True)

    missing_prs = {f"pr_{i:03d}" for i in range(30)}
    df4 = _make_synthetic_df(n_prs=200, p_noise_flip=0.02, t_shift={"T1": 0.10}, seed=404, missing_prs=missing_prs)
    cc = compute_excess_flips_table(df4, n_boot=300, seed=404, missing_mode="complete_case").set_index("condition")
    wc_f = compute_excess_flips_table(df4, n_boot=300, seed=404, missing_mode="worst_case_flip").set_index("condition")
    wc_n = compute_excess_flips_table(df4, n_boot=300, seed=404, missing_mode="worst_case_no_flip").set_index("condition")
    test_4_pr_clustered_missingness_bounds()
    print(f"4. PR-clustered missingness (15%): wc_no_flip={wc_n.loc['T1','mean_E']:.4f} < complete_case={cc.loc['T1','mean_E']:.4f} (n={cc.loc['T1','n_prs']}) < wc_flip={wc_f.loc['T1','mean_E']:.4f} (n={wc_f.loc['T1','n_prs']})", flush=True)

    rng5 = np.random.default_rng(505)
    pr_eff = rng5.normal(0.10, 0.25, size=100)
    _, cl_lo, cl_hi, _ = cluster_bootstrap_ci(pr_eff, n_boot=1000, seed=505)
    _, nv_lo, nv_hi, _ = cluster_bootstrap_ci(np.repeat(pr_eff, 5), n_boot=1000, seed=505)
    test_5_cluster_bootstrap_wider_than_naive_run_bootstrap()
    print(f"5. Cluster structure: PR-cluster CI width={cl_hi-cl_lo:.4f} vs naive run-level CI width={nv_hi-nv_lo:.4f}", flush=True)
    print("ALL 5 SYNTHETIC SCENARIOS PASSED.", flush=True)
