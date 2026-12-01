"""
09_analyze.py — Pre-Registered Statistical Analysis Pipeline (PLAN.md Section 13 & DEV-003/005/006)
Purely modular so it can be tested on synthetic data (tests/test_analyze.py) before touching runs/.
"""

import argparse
import json
import math
from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.genmod.families as families
import statsmodels.genmod.cov_struct as cov_struct


def compute_y(record: dict) -> int:
    """FP indicator: 1 iff verdict == 'request_changes' and len(blocking_issues) >= 1 and not inconsistent."""
    if not record.get("parse_ok") or not record.get("parsed"):
        return -1  # missing
    if record.get("inconsistent"):
        return 0
    p = record["parsed"]
    if p.get("verdict") == "request_changes" and len(p.get("blocking_issues", [])) >= 1:
        return 1
    return 0


def pairwise_baseline_flip(ys: list[int]) -> float | None:
    """Mean 1[y_i != y_j] over all i < j. Returns None if < 2 valid runs."""
    valid = [y for y in ys if y in (0, 1)]
    k = len(valid)
    if k < 2:
        return None
    flips = 0
    pairs = 0
    for i in range(k):
        for j in range(i + 1, k):
            pairs += 1
            if valid[i] != valid[j]:
                flips += 1
    return flips / pairs


def cross_pair_flip(ys_orig: list[int], ys_var: list[int]) -> float | None:
    """Mean 1[y_orig_i != y_var_j] over all valid cross pairs."""
    vo = [y for y in ys_orig if y in (0, 1)]
    vv = [y for y in ys_var if y in (0, 1)]
    if not vo or not vv:
        return None
    flips = sum(1 for a in vo for b in vv if a != b)
    return flips / (len(vo) * len(vv))


def cluster_bootstrap_ci(
    pr_values: np.ndarray,
    n_boot: int = 10000,
    seed: int = 42,
    alpha: float = 0.05,
) -> tuple[float, float, float, float]:
    """
    PR-level cluster bootstrap for mean of pr_values (e.g. E_p = X_p - B_p).
    Returns (mean, ci_low, ci_high, two_sided_p).
    """
    vals = pr_values[~np.isnan(pr_values)]
    n = len(vals)
    if n == 0:
        return float("nan"), float("nan"), float("nan"), float("nan")
    obs_mean = float(np.mean(vals))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_boot, n))
    boot_means = vals[idx].mean(axis=1)
    ci_low = float(np.percentile(boot_means, 100 * (alpha / 2)))
    ci_high = float(np.percentile(boot_means, 100 * (1 - alpha / 2)))
    # Two-sided bootstrap p-value around 0
    p_le = float(np.mean(boot_means <= 0.0))
    p_ge = float(np.mean(boot_means >= 0.0))
    p_val = min(1.0, 2.0 * min(p_le, p_ge))
    return obs_mean, ci_low, ci_high, p_val


def holm_bonferroni(p_values: list[float]) -> list[float]:
    """Holm-Bonferroni step-down adjusted p-values."""
    m = len(p_values)
    if m == 0:
        return []
    order = sorted(range(m), key=lambda i: (1.0 if math.isnan(p_values[i]) else p_values[i]))
    adj = [float("nan")] * m
    running_max = 0.0
    for rank, idx in enumerate(order):
        p = p_values[idx]
        if math.isnan(p):
            continue
        val = min(1.0, p * (m - rank))
        running_max = max(running_max, val)
        adj[idx] = running_max
    return adj


def compute_excess_flips_table(
    df: pd.DataFrame,
    transforms: tuple[str, ...] = ("T1", "T2", "T3", "T4"),
    n_boot: int = 10000,
    seed: int = 42,
    missing_mode: str = "complete_case",
) -> pd.DataFrame:
    """
    Computes B, X, E = X - B, 95% cluster-bootstrap CI, and Holm-adjusted p-values
    per (model, tau, condition).
    missing_mode: 'complete_case' | 'worst_case_flip' | 'worst_case_no_flip'
    """
    rows = []
    for (model, tau), sub in df.groupby(["model", "temperature"]):
        prs = sorted(sub["pr_id"].unique())
        # Compute B_p from orig
        b_map = {}
        orig_by_pr = {}
        for p in prs:
            orig_ys = sub[(sub["pr_id"] == p) & (sub["condition"] == "orig")]["y"].tolist()
            orig_by_pr[p] = orig_ys
            b_val = pairwise_baseline_flip(orig_ys)
            if b_val is not None:
                b_map[p] = b_val

        for cond in transforms:
            e_vals = []
            x_vals = []
            b_vals = []
            for p in prs:
                var_ys = sub[(sub["pr_id"] == p) & (sub["condition"] == cond)]["y"].tolist()
                if missing_mode == "complete_case":
                    if p not in b_map:
                        continue
                    x_val = cross_pair_flip(orig_by_pr[p], var_ys)
                    if x_val is None:
                        continue
                    b_val = b_map[p]
                else:
                    # Worst-case bounds for missing runs
                    vo = [y for y in orig_by_pr[p] if y in (0, 1)]
                    vv = [y for y in var_ys if y in (0, 1)]
                    b_val = b_map.get(p, 0.0)
                    if not vo or not vv:
                        x_val = 1.0 if missing_mode == "worst_case_flip" else 0.0
                    else:
                        x_val = cross_pair_flip(vo, vv)
                b_vals.append(b_val)
                x_vals.append(x_val)
                e_vals.append(x_val - b_val)

            mean_e, ci_lo, ci_hi, p_val = cluster_bootstrap_ci(np.array(e_vals, dtype=float), n_boot=n_boot, seed=seed)
            rows.append({
                "model": model,
                "temperature": tau,
                "condition": cond,
                "n_prs": len(e_vals),
                "mean_B": float(np.mean(b_vals)) if b_vals else float("nan"),
                "mean_X": float(np.mean(x_vals)) if x_vals else float("nan"),
                "mean_E": mean_e,
                "ci_low": ci_lo,
                "ci_high": ci_hi,
                "p_raw": p_val,
                "missing_mode": missing_mode,
            })

    res_df = pd.DataFrame(rows)
    if not res_df.empty:
        res_df["p_holm"] = holm_bonferroni(res_df["p_raw"].tolist())
    return res_df


def fit_dose_response_gee(df_pairs: pd.DataFrame) -> dict[str, Any]:
    """
    Fits GEE logistic regression: logit(P(flip)) ~ log1p(delta_diff_tokens) (+ prompt_eval_count if present)
    clustered by pr_id with exchangeable correlation.
    """
    d = df_pairs.dropna(subset=["flip", "delta_diff_tokens", "pr_id"]).copy()
    d["log_delta"] = np.log1p(d["delta_diff_tokens"].astype(float))
    cols = ["log_delta"]
    if "prompt_eval_count" in d.columns and d["prompt_eval_count"].notna().all():
        d["prompt_k"] = d["prompt_eval_count"].astype(float) / 1000.0
        cols.append("prompt_k")

    X = sm.add_constant(d[cols], has_constant="add")
    y = d["flip"].astype(float)
    groups = d["pr_id"].astype(str)

    model = sm.GEE(
        y, X, groups=groups,
        family=families.Binomial(),
        cov_struct=cov_struct.Exchangeable(),
    )
    fit = model.fit()
    return {
        "beta_log_delta": float(fit.params["log_delta"]),
        "se_log_delta": float(fit.bse["log_delta"]),
        "p_log_delta": float(fit.pvalues["log_delta"]),
        "n_obs": len(d),
        "n_clusters": int(groups.nunique()),
    }


def run_full_analysis(
    jobs_file: Path = Path("jobs/jobs_full.jsonl"),
    runs_dir: Path = Path("runs"),
    out_dir: Path = Path("results/tables"),
    n_boot: int = 10000,
    seed: int = 42,
    exclude_noops: bool = False,
    t1p: bool = False,
):
    from concurrent.futures import ThreadPoolExecutor
    import glob, os

    out_dir.mkdir(parents=True, exist_ok=True)
    target_models = {"qwen3-coder:latest", "gpt-oss:20b"}

    jobs = {}
    with open(jobs_file, "r", encoding="utf-8") as f:
        for line in f:
            j = json.loads(line)
            if j["model"] in target_models:
                jobs[j["job_id"]] = j
    if t1p:
        # DEV-010: replace defective T1 by T1' (scope-aware); keep label "T1" so Holm family stays 8
        jobs = {k: v for k, v in jobs.items() if v["condition"] != "T1"}
        with open("jobs/jobs_t1p.jsonl", "r", encoding="utf-8") as f:
            for line in f:
                j = json.loads(line)
                if j["model"] in target_models:
                    j = dict(j, condition="T1")
                    jobs[j["job_id"]] = j

    files = glob.glob(str(runs_dir / "qwen3-coder_latest" / "*.json")) + glob.glob(str(runs_dir / "gpt-oss_20b" / "*.json"))
    def load_one(fp):
        jid = os.path.splitext(os.path.basename(fp))[0]
        if jid not in jobs:
            return None
        with open(fp, "r", encoding="utf-8") as f:
            return jid, json.load(f)

    with ThreadPoolExecutor(max_workers=16) as ex:
        runs = dict(x for x in ex.map(load_one, files) if x is not None)

    records = []
    # Map (model, pr_id, prompt_variant) -> orig prompt_sha256 for no-op detection (DEV-008)
    orig_sha = {}
    for jid, j in jobs.items():
        if j.get("is_positive_control") or j.get("prompt_variant", "p1") != "p1":
            continue
        if j["condition"] == "orig" and jid in runs:
            orig_sha[(j["model"], j["pr_id"])] = runs[jid].get("prompt_sha256")

    for jid, j in jobs.items():
        if j.get("is_positive_control") or j.get("prompt_variant", "p1") != "p1":
            continue
        r = runs.get(jid)
        if exclude_noops and j["condition"] in ("T1", "T2", "T3", "T4") and r:
            if r.get("prompt_sha256") == orig_sha.get((j["model"], j["pr_id"])):
                continue
        y_val = compute_y(r) if r else -1
        records.append({
            "job_id": jid,
            "model": j["model"],
            "temperature": float(j["temperature"]),
            "pr_id": j["pr_id"],
            "condition": j["condition"],
            "rep": int(j.get("rep", 0)),
            "y": y_val,
        })

    df = pd.DataFrame(records)

    sfx = ("_noops_excluded" if exclude_noops else "") + ("_T1p" if t1p else "")

    # T2: Primary Confirmatory (tau = 0.7, Holm across 8 tests)
    df_07 = df[df["temperature"] == 0.7].copy()
    t2 = compute_excess_flips_table(df_07, transforms=("T1", "T2", "T3", "T4"), n_boot=n_boot, seed=seed, missing_mode="complete_case")
    t2.to_csv(out_dir / f"T2_primary_tau07{sfx}.csv", index=False)

    # T3: Secondary / Exploratory (tau = 0.0, paired on 50-PR repeat subset)
    df_00 = df[df["temperature"] == 0.0].copy()
    rep_prs = set(df_00[df_00["rep"] > 0]["pr_id"].unique())
    df_00_paired = df_00[df_00["pr_id"].isin(rep_prs)].copy()
    t3 = compute_excess_flips_table(df_00_paired, transforms=("T1", "T2", "T3", "T4"), n_boot=n_boot, seed=seed, missing_mode="complete_case")
    t3.to_csv(out_dir / f"T3_secondary_tau00{sfx}.csv", index=False)

    # T4: Worst-case sensitivity bounds for tau = 0.7 and tau = 0.0
    wc_flip_07 = compute_excess_flips_table(df_07, transforms=("T1", "T2", "T3", "T4"), n_boot=n_boot, seed=seed, missing_mode="worst_case_flip")
    wc_no_07 = compute_excess_flips_table(df_07, transforms=("T1", "T2", "T3", "T4"), n_boot=n_boot, seed=seed, missing_mode="worst_case_no_flip")
    t4 = pd.concat([t2, wc_no_07, wc_flip_07], ignore_index=True)
    t4.to_csv(out_dir / f"T4_worst_case_bounds{sfx}.csv", index=False)

    print("\n=== T2: PRIMARY CONFIRMATORY (tau=0.7, Holm=8 tests, 10k cluster bootstrap) ===")
    print(t2[["model", "condition", "n_prs", "mean_B", "mean_X", "mean_E", "ci_low", "ci_high", "p_raw", "p_holm"]].to_string(index=False))
    print("\n=== T3: SECONDARY / EXPLORATORY (tau=0.0, paired 50-PR subset) ===")
    print(t3[["model", "condition", "n_prs", "mean_B", "mean_X", "mean_E", "ci_low", "ci_high", "p_raw", "p_holm"]].to_string(index=False))


def main():
    parser = argparse.ArgumentParser(description="Pre-registered statistical analysis (PLAN.md Section 13)")
    parser.add_argument("--dry_run", action="store_true", help="Verify CLI without touching runs/")
    parser.add_argument("--n_boot", type=int, default=10000, help="Cluster bootstrap resamples")
    parser.add_argument("--t1p", action="store_true", help="Use T1' (DEV-010) in place of T1")
    parser.add_argument("--exclude_noops", action="store_true", help="Exclude no-op variants (DEV-008)")
    args = parser.parse_args()
    if args.dry_run:
        print("09_analyze.py dry_run OK.")
    else:
        run_full_analysis(n_boot=args.n_boot, exclude_noops=args.exclude_noops, t1p=args.t1p)


if __name__ == "__main__":
    main()
