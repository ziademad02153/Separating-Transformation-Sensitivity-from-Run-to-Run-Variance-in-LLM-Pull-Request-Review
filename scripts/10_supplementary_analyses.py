"""
10_supplementary_analyses.py — GEE (with prompt_eval_count), Dose-Response (H3),
99.375% Bonferroni CIs, Controls (N, pos_ctrl, P1 vs P2), and Manual Audit Sample.
"""

import json, glob, os, random, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.genmod.families as families
import statsmodels.genmod.cov_struct as cov_struct

import importlib
an = importlib.import_module("scripts.09_analyze")


def token_levenshtein_approx(a: str, b: str) -> int:
    """Fast token-level symmetric diff count (or exact Levenshtein for <=400 tokens)."""
    wa, wb = a.split(), b.split()
    if len(wa) <= 400 and len(wb) <= 400:
        # Standard DP Levenshtein
        dp = list(range(len(wb) + 1))
        for i, ca in enumerate(wa, 1):
            prev = dp[0]
            dp[0] = i
            for j, cb in enumerate(wb, 1):
                cur = dp[j]
                dp[j] = prev if ca == cb else 1 + min(prev, dp[j], dp[j - 1])
                prev = cur
        return dp[-1]
    # Fallback for very large diffs: multiset symmetric difference
    from collections import Counter
    ca, cb = Counter(wa), Counter(wb)
    return sum((ca - cb).values()) + sum((cb - ca).values())


def main():
    out_dir = Path("results/tables")
    out_dir.mkdir(parents=True, exist_ok=True)
    target_models = {"qwen3-coder:latest", "gpt-oss:20b"}

    jobs = {}
    with open("jobs/jobs_full.jsonl", "r", encoding="utf-8") as f:
        for line in f:
            j = json.loads(line)
            if j["model"] in target_models:
                jobs[j["job_id"]] = j

    files = glob.glob("runs/qwen3-coder_latest/*.json") + glob.glob("runs/gpt-oss_20b/*.json")
    def load_one(fp):
        jid = os.path.splitext(os.path.basename(fp))[0]
        if jid not in jobs:
            return None
        with open(fp, "r", encoding="utf-8") as f:
            return jid, json.load(f)

    with ThreadPoolExecutor(max_workers=16) as ex:
        runs = dict(x for x in ex.map(load_one, files) if x is not None)

    # Map orig prompt_sha256 for no-op detection
    orig_sha = {}
    for jid, j in jobs.items():
        if not j.get("is_positive_control") and j.get("prompt_variant", "p1") == "p1" and j["condition"] == "orig" and jid in runs:
            orig_sha[(j["model"], j["pr_id"])] = runs[jid].get("prompt_sha256")

    # 1. Bonferroni 99.375% CI (alpha = 0.05/8 = 0.00625) on no-op excluded tau=0.7
    rows_07 = []
    for jid, j in jobs.items():
        if j.get("is_positive_control") or j.get("prompt_variant", "p1") != "p1" or float(j["temperature"]) != 0.7:
            continue
        r = runs.get(jid)
        if not r:
            continue
        if j["condition"] in ("T1", "T2", "T3", "T4") and r.get("prompt_sha256") == orig_sha.get((j["model"], j["pr_id"])):
            continue
        rows_07.append({
            "model": j["model"], "temperature": 0.7, "pr_id": j["pr_id"],
            "condition": j["condition"], "y": an.compute_y(r),
            "prompt_eval_count": r.get("prompt_eval_count", 0),
        })
    df_07 = pd.DataFrame(rows_07)

    print("=== 1) BONFERRONI-ADJUSTED 99.375% CI (alpha=0.05/8, tau=0.7, no-ops excluded) ===", flush=True)
    for (m, tau), sub in df_07.groupby(["model", "temperature"]):
        prs = sorted(sub["pr_id"].unique())
        b_map, orig_by_pr = {}, {}
        for p in prs:
            oys = sub[(sub["pr_id"] == p) & (sub["condition"] == "orig")]["y"].tolist()
            orig_by_pr[p] = oys
            bv = an.pairwise_baseline_flip(oys)
            if bv is not None:
                b_map[p] = bv
        for cond in ("T1", "T2", "T3", "T4"):
            evals = []
            for p in prs:
                if p not in b_map:
                    continue
                vys = sub[(sub["pr_id"] == p) & (sub["condition"] == cond)]["y"].tolist()
                xv = an.cross_pair_flip(orig_by_pr[p], vys)
                if xv is not None:
                    evals.append(xv - b_map[p])
            mean_e, lo, hi, _ = an.cluster_bootstrap_ci(np.array(evals), n_boot=10000, seed=42, alpha=0.05/8.0)
            print(f"  {m:18s} {cond} (n={len(evals):3d}): mean_E={mean_e:+.4f}, 99.375% CI=[{lo:+.4f}, {hi:+.4f}]", flush=True)

    # 2. GEE for H1 (FP ~ is_variant + prompt_eval_count_k)
    print("\n=== 2) GEE FOR H1 WITH PROMPT LENGTH COVARIATE (tau=0.7, no-ops excluded) ===", flush=True)
    gee_rows = []
    for m in sorted(df_07["model"].unique()):
        sub_m = df_07[(df_07["model"] == m) & (df_07["y"].isin([0, 1]))].copy()
        for cond in ("T1", "T2", "T3", "T4"):
            d = sub_m[sub_m["condition"].isin(["orig", cond])].copy()
            d["is_var"] = (d["condition"] == cond).astype(float)
            d["prompt_k"] = d["prompt_eval_count"].astype(float) / 1000.0
            X = sm.add_constant(d[["is_var", "prompt_k"]], has_constant="add")
            fit = sm.GEE(d["y"].astype(float), X, groups=d["pr_id"].astype(str),
                         family=families.Binomial(), cov_struct=cov_struct.Exchangeable()).fit()
            gee_rows.append({
                "model": m, "condition": cond,
                "beta_var": float(fit.params["is_var"]), "se_var": float(fit.bse["is_var"]),
                "p_var": float(fit.pvalues["is_var"]), "beta_prompt_k": float(fit.params["prompt_k"]),
                "n_obs": len(d), "n_prs": int(d["pr_id"].nunique()),
            })
            print(f"  {m:18s} {cond}: beta_var={fit.params['is_var']:+.4f} (SE={fit.bse['is_var']:.4f}, p={fit.pvalues['is_var']:.4g}) | beta_prompt_k={fit.params['prompt_k']:+.4f}", flush=True)
    pd.DataFrame(gee_rows).to_csv(out_dir / "Table_H1_gee_prompt_cov.csv", index=False)

    # 3. Dose-response GEE (H3)
    print("\n=== 3) DOSE-RESPONSE GEE (H3: flip ~ log1p(delta_diff_tokens) + prompt_k) ===", flush=True)
    delta_cache = {}
    sel_prs = sorted(df_07["pr_id"].unique())
    for pid in sel_prs:
        o_path = Path("data/variants") / pid / "orig.diff"
        if not o_path.exists():
            continue
        o_txt = o_path.read_text(encoding="utf-8")
        for cond in ("T1", "T2", "T3", "T4"):
            v_path = Path("data/variants") / pid / f"{cond}.diff"
            if v_path.exists():
                delta_cache[(pid, cond)] = token_levenshtein_approx(o_txt, v_path.read_text(encoding="utf-8"))

    dose_rows = []
    for m in sorted(df_07["model"].unique()):
        sub_m = df_07[(df_07["model"] == m) & (df_07["y"].isin([0, 1]))]
        orig_mean_y = sub_m[sub_m["condition"] == "orig"].groupby("pr_id")["y"].mean().to_dict()
        pair_recs = []
        for _, r in sub_m[sub_m["condition"].isin(["T1", "T2", "T3", "T4"])].iterrows():
            pid = r["pr_id"]
            if pid not in orig_mean_y:
                continue
            dtok = delta_cache.get((pid, r["condition"]), 0)
            if dtok == 0:
                continue
            # Binary flip against majority/mean orig or probabilistic? Use orig runs pair-wise?
            # Standard: compare against PR's orig mode (or 1[y != round(orig_mean)])
            flip = int(r["y"] != round(orig_mean_y[pid]))
            pair_recs.append({
                "pr_id": pid, "flip": flip,
                "delta_diff_tokens": dtok, "prompt_eval_count": r["prompt_eval_count"],
            })
        dp = pd.DataFrame(pair_recs)
        res_h3 = an.fit_dose_response_gee(dp)
        dose_rows.append({"model": m, **res_h3})
        print(f"  {m:18s}: beta_log_delta={res_h3['beta_log_delta']:+.4f} (SE={res_h3['se_log_delta']:.4f}, p={res_h3['p_log_delta']:.4g}, n_obs={res_h3['n_obs']}, n_prs={res_h3['n_clusters']})", flush=True)
    pd.DataFrame(dose_rows).to_csv(out_dir / "Table_H3_dose_response.csv", index=False)

    # 4. Controls summary (N, pos_ctrl, P2)
    print("\n=== 4) CONTROLS SUMMARY (N, Positive Controls, P2) ===", flush=True)
    for m in sorted(target_models):
        n_ys = [an.compute_y(runs[jid]) for jid, j in jobs.items() if j["model"] == m and j["condition"] == "N" and jid in runs]
        n_valid = [y for y in n_ys if y in (0, 1)]
        pos_ys = [an.compute_y(runs[jid]) for jid, j in jobs.items() if j["model"] == m and j.get("is_positive_control") and jid in runs]
        pos_valid = [y for y in pos_ys if y in (0, 1)]
        p2_ys = [an.compute_y(runs[jid]) for jid, j in jobs.items() if j["model"] == m and j.get("prompt_variant") == "p2_sensitivity" and jid in runs]
        p2_valid = [y for y in p2_ys if y in (0, 1)]
        print(f"  {m:18s} | N detection={sum(n_valid)/max(1,len(n_valid)):.3f} ({sum(n_valid)}/{len(n_valid)}) | pos_ctrl detection={sum(pos_valid)/max(1,len(pos_valid)):.3f} ({sum(pos_valid)}/{len(pos_valid)}) | P2 FP={sum(p2_valid)/max(1,len(p2_valid)):.3f} ({sum(p2_valid)}/{len(p2_valid)})", flush=True)

    # 5. Prepare Manual Audit Sample (100 random orig blocking issues + 40 T1 0->1 flips per model)
    rng = random.Random(42)
    orig_issues = []
    for jid, j in jobs.items():
        if float(j["temperature"]) == 0.7 and j.get("prompt_variant", "p1") == "p1" and not j.get("is_positive_control") and j["condition"] == "orig":
            r = runs.get(jid)
            if r and r.get("parse_ok") and r["parsed"].get("blocking_issues"):
                for b in r["parsed"]["blocking_issues"]:
                    orig_issues.append({
                        "sample_type": "orig_blocking_issue",
                        "model": j["model"], "pr_id": j["pr_id"], "job_id": jid,
                        "file": b.get("file"), "line": b.get("line"), "category": b.get("category"),
                        "description": b.get("description"), "audit_label": ""
                    })
    rng.shuffle(orig_issues)
    audit_orig = orig_issues[:100]

    audit_t1 = []
    for m in sorted(target_models):
        # Find T1 0->1 flips (orig mean y < 0.5 and T1 run has y == 1)
        orig_y = {}
        for jid, j in jobs.items():
            if j["model"] == m and float(j["temperature"]) == 0.7 and j.get("prompt_variant", "p1") == "p1" and not j.get("is_positive_control") and j["condition"] == "orig":
                r = runs.get(jid)
                if r and r.get("parse_ok"):
                    orig_y.setdefault(j["pr_id"], []).append(an.compute_y(r))
        flips_01 = []
        for jid, j in jobs.items():
            if j["model"] == m and float(j["temperature"]) == 0.7 and j.get("prompt_variant", "p1") == "p1" and not j.get("is_positive_control") and j["condition"] == "T1":
                r = runs.get(jid)
                if r and r.get("parse_ok") and an.compute_y(r) == 1:
                    oys = orig_y.get(j["pr_id"], [])
                    if oys and (sum(oys) / len(oys)) < 0.5 and r.get("prompt_sha256") != orig_sha.get((m, j["pr_id"])):
                        flips_01.append({
                            "sample_type": "T1_0_to_1_flip",
                            "model": m, "pr_id": j["pr_id"], "job_id": jid,
                            "file": (r["parsed"]["blocking_issues"][0].get("file") if r["parsed"]["blocking_issues"] else ""),
                            "line": (r["parsed"]["blocking_issues"][0].get("line") if r["parsed"]["blocking_issues"] else ""),
                            "category": (r["parsed"]["blocking_issues"][0].get("category") if r["parsed"]["blocking_issues"] else ""),
                            "description": (r["parsed"]["blocking_issues"][0].get("description") if r["parsed"]["blocking_issues"] else ""),
                            "audit_label": ""
                        })
        rng.shuffle(flips_01)
        audit_t1.extend(flips_01[:40])

    audit_all = audit_orig + audit_t1
    pd.DataFrame(audit_all).to_csv("results/manual_audit_sample.csv", index=False)
    print(f"\nSaved manual audit sample: {len(audit_orig)} orig + {len(audit_t1)} T1 0->1 flips -> results/manual_audit_sample.csv", flush=True)


if __name__ == "__main__":
    main()
