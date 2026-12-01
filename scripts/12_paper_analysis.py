"""
12_paper_analysis.py — Final analysis used by the manuscript (DEV-010: T1' replaces T1).

Reads jobs/jobs_full.jsonl + jobs/jobs_t1p.jsonl and runs/<model>/*.json, reproduces the pre-registered
estimands with the SAME functions as 09_analyze.py (cluster bootstrap, Holm over 8 tests, SESOI = 5 pp),
validates the reproduction against the stored CSVs, and writes everything the paper needs to
results/paper/ : tables (csv), LaTeX fragments (paper/tables), figures (paper/figures), numbers.json.
Nothing in runs/ is modified.
"""
from __future__ import annotations

import glob
import importlib
import json
import math
import os
import sys
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.genmod.cov_struct as cov_struct
import statsmodels.genmod.families as families

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
an = importlib.import_module("scripts.09_analyze")

OUT = ROOT / "results" / "paper"
TEX = ROOT / "paper" / "tables"
FIG = ROOT / "paper" / "figures"
for d in (OUT, TEX, FIG):
    d.mkdir(parents=True, exist_ok=True)

MODELS = {"qwen3-coder:latest": "qwen3-coder_latest", "gpt-oss:20b": "gpt-oss_20b"}
SHORT = {"qwen3-coder:latest": "Qwen3-Coder", "gpt-oss:20b": "gpt-oss-20b"}
TR = ("T1p", "T2", "T3", "T4")
LABEL = {"T1p": "T1$'$", "T1": "T1 (defective)", "T2": "T2", "T3": "T3", "T4": "T4"}
SESOI = 0.05
N_BOOT = 10000
N_BOOT_SENS = 4000
SEEDS = [101, 102, 103, 104, 105]
NUM: dict = {}          # numbers exported to LaTeX macros / json


# ----------------------------------------------------------------------------- loading

def load():
    jobs = {}
    for fn in ("jobs/jobs_full.jsonl", "jobs/jobs_t1p.jsonl"):
        with open(ROOT / fn, encoding="utf-8") as f:
            for line in f:
                j = json.loads(line)
                if j["model"] in MODELS:
                    jobs[j["job_id"]] = j
    files = []
    for d in MODELS.values():
        files += glob.glob(str(ROOT / "runs" / d / "*.json"))

    def one(fp):
        jid = os.path.splitext(os.path.basename(fp))[0]
        if jid not in jobs:
            return None
        with open(fp, encoding="utf-8") as f:
            return jid, json.load(f)

    with ThreadPoolExecutor(16) as ex:
        runs = dict(x for x in ex.map(one, files) if x is not None)
    return jobs, runs


def yvals(r):
    if r is None or not r.get("parse_ok") or not r.get("parsed"):
        return -1, -1, -1, -1
    p = r["parsed"]
    v = int(p.get("verdict") == "request_changes")
    b = int(len(p.get("blocking_issues", [])) >= 1)
    y = an.compute_y(r)
    return y, v, b, (-1 if r.get("inconsistent") else y)


def build_df(jobs, runs):
    rows = []
    for jid, j in jobs.items():
        r = runs.get(jid)
        y, yv, yb, yx = yvals(r)
        rows.append({
            "job_id": jid, "model": j["model"], "temperature": float(j["temperature"]),
            "pr_id": j["pr_id"], "repo": j["repo"], "condition": j["condition"],
            "seed": int(j["seed"]), "rep": int(j.get("rep", 0)), "pv": j.get("prompt_variant", "p1"),
            "posctrl": bool(j.get("is_positive_control")),
            "has_run": r is not None, "parse_ok": bool(r and r.get("parse_ok")),
            "done": (r or {}).get("done_reason"), "inconsistent": bool(r and r.get("inconsistent")),
            "sha": (r or {}).get("prompt_sha256"), "ptok": (r or {}).get("prompt_eval_count"),
            "etok": (r or {}).get("eval_count"),
            "y": y, "y_verdict": yv, "y_block": yb, "y_excl": yx,
        })
    df = pd.DataFrame(rows)
    main = df[(df.pv == "p1") & (~df.posctrl)]
    osha = main[main.condition == "orig"].dropna(subset=["sha"]).groupby(["model", "pr_id"])["sha"].first().to_dict()
    key = list(zip(df.model, df.pr_id))
    df["orig_sha"] = [osha.get(k) for k in key]
    df["is_noop_run"] = (df.sha.notna()) & (df.sha == df.orig_sha)
    grp = df[df.condition.isin(TR + ("T1",))].groupby(["model", "pr_id", "condition"])["is_noop_run"].any()
    df["noop"] = [bool(grp.get((m, p, c), False)) if c in TR + ("T1",) else False
                  for m, p, c in zip(df.model, df.pr_id, df.condition)]
    return df


# ----------------------------------------------------------------------------- estimands

def sesoi_class(lo, hi, s=SESOI):
    if lo > s:
        return "above"
    if hi < -s:
        return "below"
    if lo >= -s and hi <= s:
        return "equiv"
    return "incon"


def per_pr(df, ycol="y", tau=0.7, transforms=TR, applied=True, restrict=None):
    """Per-PR B, X, E (complete case) exactly as 09_analyze.compute_excess_flips_table."""
    d = df[(df.pv == "p1") & (~df.posctrl) & (df.temperature == tau)]
    ys = {k: g[ycol].tolist() for k, g in d.groupby(["model", "pr_id", "condition"])}
    noop = d[d.condition.isin(transforms)].groupby(["model", "pr_id", "condition"])["noop"].any().to_dict()
    rows = []
    for m in MODELS:
        prs = sorted(d[d.model == m].pr_id.unique())
        for c in transforms:
            for p in prs:
                if applied and noop.get((m, p, c), False):
                    continue
                if restrict is not None and (m, p, c) not in restrict:
                    continue
                o = ys.get((m, p, "orig"), [])
                b = an.pairwise_baseline_flip(o)
                if b is None:
                    continue
                x = an.cross_pair_flip(o, ys.get((m, p, c), []))
                if x is None:
                    continue
                rows.append({"model": m, "tau": tau, "cond": c, "pr_id": p, "B": b, "X": x, "E": x - b})
    return pd.DataFrame(rows)


def summarize(pp, n_boot=N_BOOT, holm=True):
    rows = []
    for m in MODELS:
        for c in pp.cond.unique() if len(pp) else []:
            s = pp[(pp.model == m) & (pp.cond == c)]
            if s.empty:
                continue
            mean_e, lo, hi, p = an.cluster_bootstrap_ci(s.E.to_numpy(float), n_boot=n_boot, seed=42)
            rows.append({"model": m, "cond": c, "n_prs": len(s), "mean_B": s.B.mean(), "mean_X": s.X.mean(),
                         "mean_E": mean_e, "ci_low": lo, "ci_high": hi, "p_raw": p, "class": sesoi_class(lo, hi)})
    t = pd.DataFrame(rows)
    if holm and not t.empty:
        t["p_holm"] = an.holm_bonferroni(t.p_raw.tolist())
    return t


def ci_mean(v, n_boot=N_BOOT):
    mean, lo, hi, _ = an.cluster_bootstrap_ci(np.asarray(v, float), n_boot=n_boot, seed=42)
    return mean, lo, hi


def pct(x, d=1):
    s = f"{100 * x:.{d}f}"
    if s.startswith("-") and float(s) == 0:
        s = s[1:]
    return s.replace("-", "$-$")


def pholm(p):
    """Holm-adjusted p: a raw bootstrap p of zero (< 2e-4) gives an adjusted value below 8 x 2e-4 = 0.0016."""
    if p == 0:
        return "$<0.002$"
    return pfmt(p)


def pfmt(p):
    if p == 0:
        return r"$<2{\times}10^{-4}$"
    return "$<$0.001" if p < 0.001 else f"{p:.3f}"


# ----------------------------------------------------------------------------- exact token Levenshtein

def lev(a: list[str], b: list[str]) -> int:
    if not a or not b:
        return max(len(a), len(b))
    vocab = {}
    A = np.array([vocab.setdefault(t, len(vocab)) for t in a])
    B = np.array([vocab.setdefault(t, len(vocab)) for t in b])
    m = len(B)
    idx = np.arange(m + 1)
    prev = idx.copy()
    for i in range(len(A)):
        cost = (B != A[i]).astype(np.int64)
        tmp = np.empty(m + 1, dtype=np.int64)
        tmp[0] = i + 1
        tmp[1:] = np.minimum(prev[:-1] + cost, prev[1:] + 1)
        prev = np.minimum.accumulate(tmp - idx) + idx
    return int(prev[-1])


# ----------------------------------------------------------------------------- latex helpers

def tex_escape(s):
    return str(s).replace("_", r"\_").replace("%", r"\%").replace("&", r"\&").replace("#", r"\#")


def write_tex(name, body):
    body = body.rstrip()
    while body.endswith("\\\\"):           # the closing row terminator is written in main.tex
        body = body[:-2].rstrip()
    with open(TEX / f"{name}.tex", "w", encoding="utf-8", newline=chr(10)) as f:
        f.write(body + chr(10))


CLS = {"above": r"$>$SESOI", "equiv": "Equiv.", "incon": "Incon.", "below": r"$<$$-$SESOI"}


def main_table_tex(t, caption_key=None, use_holm=True, use_class=True):
    lines = []
    for m in MODELS:
        first = True
        for c in TR:
            r = t[(t.model == m) & (t.cond == c)]
            if r.empty:
                continue
            r = r.iloc[0]
            mm = rf"\multirow{{4}}{{*}}{{{SHORT[m]}}}" if first else ""
            first = False
            ph = pholm(r.p_holm) if use_holm else "--"
            lines.append(
                f"{mm} & {LABEL[c].replace(chr(39), chr(39))} & {int(r.n_prs)} & {pct(r.mean_B)} & {pct(r.mean_X)} & "
                f"{pct(r.mean_E)} & [{pct(r.ci_low)}, {pct(r.ci_high)}] & {pfmt(r.p_raw)} & {ph}" + (f" & {CLS[r['class']]}" if use_class else "") + " \\\\")
        lines.append(r"\midrule" if m == list(MODELS)[0] else "")
    return "\n".join(lines).rstrip("\n")


# ============================================================================= main

def main():
    print("loading ...", flush=True)
    jobs, runs = load()
    df = build_df(jobs, runs)
    print(f"jobs={len(jobs)} runs={len(runs)}", flush=True)
    NUM["n_jobs"] = len(jobs)
    NUM["n_runs"] = len(runs)

    # ------------------------------------------------------------ corpus
    prs = [json.loads(l) for l in open(ROOT / "data/manifest/selected_prs.jsonl", encoding="utf-8")]
    corpus = pd.DataFrame(prs)
    repo_counts = corpus.repo.value_counts()
    NUM["n_prs"] = len(corpus)
    NUM["n_repos"] = int(repo_counts.shape[0])
    NUM["lines_median"] = float(corpus.n_lines.median())
    NUM["lines_q1"], NUM["lines_q3"] = [float(corpus.n_lines.quantile(q)) for q in (0.25, 0.75)]
    NUM["lines_min"], NUM["lines_max"] = int(corpus.n_lines.min()), int(corpus.n_lines.max())
    NUM["files_median"] = float(corpus.n_files.median())
    metas = {p["instance_id"]: json.loads((ROOT / "data/variants" / p["instance_id"] / "meta.json").read_text(encoding="utf-8"))
             for p in prs}
    otok = [m["orig_tokens"] for m in metas.values()]
    NUM["otok_median"] = float(np.median(otok))
    orig_main = df[(df.condition == "orig") & (df.pv == "p1") & (~df.posctrl) & (df.temperature == 0.7)]
    for m in MODELS:
        k = SHORT[m].replace("-", "").replace("3", "").lower()
        NUM[f"ptok_median_{k}"] = float(orig_main[orig_main.model == m].ptok.median())
    lines = [f"{tex_escape(r)} & {n} \\\\" for r, n in repo_counts.items()]
    write_tex("tab_repos", "\n".join(lines))
    repo_of = dict(zip(corpus.instance_id, corpus.repo))

    # ------------------------------------------------------------ variants description
    vrows = []
    for c in ("T1p", "T2", "T3", "T4"):
        ms = [metas[p]["variants"][c] for p in corpus.instance_id]
        applied = [v for v in ms if not v["no_op"]]
        vrows.append({"cond": c, "applied": len(applied), "noop": len(ms) - len(applied),
                      "noop_rate": (len(ms) - len(applied)) / len(ms),
                      "sites_median": float(np.median([v["n_sites"] for v in applied])) if applied else float("nan"),
                      "sites_q1": float(np.percentile([v["n_sites"] for v in applied], 25)) if applied else float("nan"),
                      "sites_q3": float(np.percentile([v["n_sites"] for v in applied], 75)) if applied else float("nan")})
    # Levenshtein dose per (pr, cond)
    dose = {}
    for p in corpus.instance_id:
        o = (ROOT / "data/variants" / p / "orig.diff").read_text(encoding="utf-8").split()
        for c in TR:
            if metas[p]["variants"][c]["no_op"]:
                continue
            v = (ROOT / "data/variants" / p / f"{c}.diff").read_text(encoding="utf-8").split()
            dose[(p, c)] = lev(o, v)
    for r in vrows:
        vals = [d for (p, c), d in dose.items() if c == r["cond"]]
        r["dose_median"] = float(np.median(vals)) if vals else float("nan")
        r["dose_q1"] = float(np.percentile(vals, 25)) if vals else float("nan")
        r["dose_q3"] = float(np.percentile(vals, 75)) if vals else float("nan")
    vdf = pd.DataFrame(vrows)
    vdf.to_csv(OUT / "variants_summary.csv", index=False)
    ver = {"T1p": ("100\\%", "100\\%"), "T2": ("98.0\\%", "98.0\\%"), "T3": ("100\\%", "100\\%"), "T4": ("94.5\\%", "94.5\\%")}
    for _, r in vdf.iterrows():
        NUM[f"applied_{r.cond}"] = int(r.applied)
        NUM[f"noop_{r.cond}"] = int(r.noop)
        NUM[f"noopr_{r.cond}"] = float(r.noop_rate)
    # old T1 bookkeeping
    ms_old = [metas[p]["variants"]["T1"] for p in corpus.instance_id]
    NUM["applied_T1old"] = sum(not v["no_op"] for v in ms_old)
    vt = []
    for _, r in vdf.iterrows():
        vt.append(f"{LABEL[r.cond]} & {int(r.applied)} & {int(r.noop)} ({pct(r.noop_rate, 0)}\\%) & "
                  f"{r.sites_median:.0f} [{r.sites_q1:.0f}, {r.sites_q3:.0f}] & {r.dose_median:.0f} [{r.dose_q1:.0f}, {r.dose_q3:.0f}] \\\\")
    write_tex("tab_variants", "\n".join(vt))

    # ------------------------------------------------------------ run quality
    q = df[(df.pv == "p1") & (~df.posctrl) & (df.condition.isin(("orig",) + TR))]
    qrows = []
    for m in MODELS:
        for tau in (0.7, 0.0):
            s = q[(q.model == m) & (q.temperature == tau)]
            qrows.append({"model": m, "tau": tau, "n": len(s), "parse_ok": s.parse_ok.mean(),
                          "length": int((s.done == "length").sum()), "inconsistent": int(s.inconsistent.sum()),
                          "missing_files": int((~s.has_run).sum())})
    qdf = pd.DataFrame(qrows)
    qdf.to_csv(OUT / "run_quality.csv", index=False)
    write_tex("tab_quality", "\n".join(
        f"{SHORT[r.model]} & {r.tau:g} & {r.n} & {pct(r.parse_ok)}\\% & {r.length} & {r.inconsistent} \\\\" for r in qdf.itertuples()))
    for r in qdf.itertuples():
        k = SHORT[r.model].replace("-", "").replace("3", "").lower() + ("t07" if r.tau == 0.7 else "t00")
        NUM[f"parse_{k}"] = float(r.parse_ok)

    # ------------------------------------------------------------ primary estimand (tau=0.7)
    print("primary ...", flush=True)
    pp_app = per_pr(df, tau=0.7, applied=True)
    pp_itt = per_pr(df, tau=0.7, applied=False)
    t_app = summarize(pp_app)
    t_itt = summarize(pp_itt)
    t_app.to_csv(OUT / "primary_applied_tau07.csv", index=False)
    t_itt.to_csv(OUT / "primary_itt_tau07.csv", index=False)

    # validation against stored CSVs
    def check(stored, mine):
        s = pd.read_csv(ROOT / "results/tables" / stored)
        s = s[s.missing_mode == "complete_case"] if "missing_mode" in s else s
        for r in s.itertuples():
            c = "T1p" if r.condition == "T1" else r.condition
            x = mine[(mine.model == r.model) & (mine.cond == c)].iloc[0]
            for a, b in ((r.mean_E, x.mean_E), (r.ci_low, x.ci_low), (r.ci_high, x.ci_high), (r.n_prs, x.n_prs), (r.p_holm, x.p_holm)):
                assert abs(a - b) < 1e-9, (stored, r.model, c, a, b)
        print(f"  reproduction OK vs {stored}", flush=True)

    check("T2_primary_tau07_noops_excluded_T1p.csv", t_app)
    check("T2_primary_tau07_T1p.csv", t_itt)

    permf = ROOT / "results" / "review" / "permutation_tests.csv"
    perm = pd.read_csv(permf) if permf.exists() else None
    prow = []
    for m_ in MODELS:
        first = True
        for c_ in TR:
            r_ = t_app[(t_app.model == m_) & (t_app.cond == c_)].iloc[0]
            i_ = t_itt[(t_itt.model == m_) & (t_itt.cond == c_)].iloc[0]
            ph = pfmt(perm[(perm.model == m_) & (perm.cond == c_)].iloc[0].p_perm_E_holm) if perm is not None else "--"
            mm = rf"\multirow{{4}}{{*}}{{{SHORT[m_]}}}" if first else ""
            first = False
            prow.append(f"{mm} & {LABEL[c_]} & {int(r_.n_prs)} & {pct(r_.mean_B)} & {pct(r_.mean_X)} & {pct(r_.mean_E)} [{pct(r_.ci_low)}, {pct(r_.ci_high)}] & "
                        f"{pholm(r_.p_holm)} & {ph} & {CLS[r_['class']]} & {pct(i_.mean_E)} [{pct(i_.ci_low)}, {pct(i_.ci_high)}] \\\\")
        prow.append(r"\midrule" if m_ == list(MODELS)[0] else "")
    write_tex("tab_primary", "\n".join(prow))
    write_tex("tab_itt", main_table_tex(t_itt, use_class=False))
    for t, nm in ((t_app, "app"), (t_itt, "itt")):
        for r in t.itertuples():
            k = f"{nm}_{SHORT[r.model].replace('-', '').replace('3', '').lower()}_{r.cond}"
            NUM[f"{k}_E"], NUM[f"{k}_lo"], NUM[f"{k}_hi"] = r.mean_E, r.ci_low, r.ci_high
            NUM[f"{k}_n"], NUM[f"{k}_ph"], NUM[f"{k}_B"], NUM[f"{k}_X"] = int(r.n_prs), r.p_holm, r.mean_B, r.mean_X
    # classes ('class' is not a valid namedtuple attribute) -> use df access
    for t, nm in ((t_app, "app"), (t_itt, "itt")):
        for _, r in t.iterrows():
            k = f"{nm}_{SHORT[r.model].replace('-', '').replace('3', '').lower()}_{r.cond}"
            NUM[f"{k}_cls"] = r["class"]

    # ------------------------------------------------------------ tau = 0 (exploratory / secondary)
    print("tau0 ...", flush=True)
    d0 = df[(df.pv == "p1") & (~df.posctrl) & (df.temperature == 0.0)]
    rep_prs = set(d0[d0.rep > 0].pr_id.unique())
    df0 = df[~((df.temperature == 0.0) & (~df.pr_id.isin(rep_prs)) & (df.condition.isin(("orig",) + TR)))]
    t0_app = summarize(per_pr(df0, tau=0.0, applied=True))
    t0_itt = summarize(per_pr(df0, tau=0.0, applied=False))
    t0_app.to_csv(OUT / "secondary_applied_tau00.csv", index=False)
    t0_itt.to_csv(OUT / "secondary_itt_tau00.csv", index=False)
    check("T3_secondary_tau00_noops_excluded_T1p.csv", t0_app)
    write_tex("tab_tau0", main_table_tex(t0_app))
    NUM["n_det_prs"] = len(rep_prs)

    # determinism at tau=0 (DEV-006): identical raw/verdict across the 3 orig runs
    det = []
    for m in MODELS:
        s = d0[(d0.model == m) & (d0.condition == "orig") & (d0.pr_id.isin(rep_prs))]
        same, tot = 0, 0
        for p, g in s.groupby("pr_id"):
            v = g[g.y >= 0].y.tolist()
            if len(v) >= 2:
                tot += 1
                same += int(len(set(v)) == 1)
        det.append({"model": m, "n_prs": tot, "same_y": same / tot if tot else float("nan")})
        NUM[f"det_{SHORT[m].replace('-', '').replace('3', '').lower()}"] = same / tot if tot else float("nan")
    pd.DataFrame(det).to_csv(OUT / "determinism_tau0.csv", index=False)

    # ------------------------------------------------------------ noise floor, FP(orig), PR-level stability
    print("noise floor / FP ...", flush=True)
    nf = []
    o07 = df[(df.pv == "p1") & (~df.posctrl) & (df.temperature == 0.7) & (df.condition == "orig")]
    stab_rows = []
    for m in MODELS:
        s = o07[o07.model == m]
        per_p = []
        bvals = []
        for p, g in s.groupby("pr_id"):
            v = [y for y in g.y.tolist() if y in (0, 1)]
            if len(v) >= 1:
                per_p.append(np.mean(v))
            b = an.pairwise_baseline_flip(g.y.tolist())
            if b is not None:
                bvals.append(b)
            if len(v) == 5:
                stab_rows.append({"model": m, "pr_id": p, "frac_rc": float(np.mean(v))})
        fp, flo, fhi = ci_mean(per_p)
        bm, blo, bhi = ci_mean(bvals)
        sp = pd.DataFrame([r for r in stab_rows if r["model"] == m])
        unan = float(((sp.frac_rc == 0) | (sp.frac_rc == 1)).mean())
        nf.append({"model": m, "n_prs": len(per_p), "FP_orig": fp, "FP_lo": flo, "FP_hi": fhi,
                   "B": bm, "B_lo": blo, "B_hi": bhi, "unanimous_prs": unan,
                   "split_prs": float(((sp.frac_rc > 0) & (sp.frac_rc < 1)).mean())})
        k = SHORT[m].replace("-", "").replace("3", "").lower()
        NUM[f"fp_{k}"], NUM[f"fplo_{k}"], NUM[f"fphi_{k}"] = fp, flo, fhi
        NUM[f"B_{k}"], NUM[f"Blo_{k}"], NUM[f"Bhi_{k}"] = bm, blo, bhi
        NUM[f"unan_{k}"], NUM[f"split_{k}"] = unan, float(((sp.frac_rc > 0) & (sp.frac_rc < 1)).mean())
        NUM[f"nstab_{k}"] = int(len(sp))
    nfdf = pd.DataFrame(nf)
    nfdf.to_csv(OUT / "noise_floor_fp.csv", index=False)
    write_tex("tab_noise", "\n".join(
        f"{SHORT[r.model]} & {r.n_prs} & {pct(r.FP_orig)} [{pct(r.FP_lo)}, {pct(r.FP_hi)}] & "
        f"{pct(r.B)} [{pct(r.B_lo)}, {pct(r.B_hi)}] & {pct(r.unanimous_prs, 1)}\\% & {pct(r.split_prs, 1)}\\% \\\\"
        for r in nfdf.itertuples()))
    stab = pd.DataFrame(stab_rows)
    stab.to_csv(OUT / "pr_stability.csv", index=False)

    # ------------------------------------------------------------ H1: FP shift + GEE
    print("H1 ...", flush=True)
    d07 = df[(df.pv == "p1") & (~df.posctrl) & (df.temperature == 0.7)]
    h1 = []
    for m in MODELS:
        for c in TR:
            sub = d07[(d07.model == m) & (d07.condition.isin(["orig", c])) & (d07.y >= 0)].copy()
            applied_prs = set(d07[(d07.model == m) & (d07.condition == c) & (~d07.noop)].pr_id)
            sub = sub[sub.pr_id.isin(applied_prs)]
            if sub.empty:
                continue
            diffs = []
            for p, g in sub.groupby("pr_id"):
                a = g[g.condition == "orig"].y
                b = g[g.condition == c].y
                if len(a) and len(b):
                    diffs.append(b.mean() - a.mean())
            dm, dlo, dhi = ci_mean(diffs)
            sub["is_var"] = (sub.condition == c).astype(float)
            sub["zlp"] = (np.log(sub.ptok.astype(float)) - np.log(sub.ptok.astype(float)).mean()) / np.log(sub.ptok.astype(float)).std()
            X = sm.add_constant(sub[["is_var", "zlp"]], has_constant="add")
            res = {"model": m, "cond": c, "n_prs": len(diffs), "dFP": dm, "dFP_lo": dlo, "dFP_hi": dhi}
            for nm, cs in (("exch", cov_struct.Exchangeable()), ("ind", cov_struct.Independence())):
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    fit = sm.GEE(sub.y.astype(float), X, groups=sub.pr_id.astype(str), family=families.Binomial(),
                                 cov_struct=cs).fit(maxiter=200)
                res[f"beta_{nm}"], res[f"se_{nm}"], res[f"p_{nm}"] = float(fit.params["is_var"]), float(fit.bse["is_var"]), float(fit.pvalues["is_var"])
                res[f"or_{nm}"] = math.exp(res[f"beta_{nm}"])
                res[f"orlo_{nm}"] = math.exp(res[f"beta_{nm}"] - 1.96 * res[f"se_{nm}"])
                res[f"orhi_{nm}"] = math.exp(res[f"beta_{nm}"] + 1.96 * res[f"se_{nm}"])
            h1.append(res)
    h1 = pd.DataFrame(h1)
    h1["p_holm_exch"] = an.holm_bonferroni(h1.p_exch.tolist())
    h1.to_csv(OUT / "h1_fp_gee.csv", index=False)
    write_tex("tab_h1", "\n".join(
        f"{SHORT[r.model] if r.cond == 'T1p' else ''} & {LABEL[r.cond]} & {pct(r.dFP)} [{pct(r.dFP_lo)}, {pct(r.dFP_hi)}] & "
        f"{r.or_exch:.2f} [{r.orlo_exch:.2f}, {r.orhi_exch:.2f}] & {pfmt(r.p_exch)} & {pfmt(r.p_holm_exch)} & {r.or_ind:.2f} \\\\"
        + (r"\midrule" if (r.model == list(MODELS)[0] and r.cond == "T4") else "")
        for r in h1.itertuples()))
    for r in h1.itertuples():
        k = f"h1_{SHORT[r.model].replace('-', '').replace('3', '').lower()}_{r.cond}"
        NUM[f"{k}_d"], NUM[f"{k}_or"], NUM[f"{k}_ph"] = r.dFP, r.or_exch, r.p_holm_exch

    # ------------------------------------------------------------ direction of flips
    dirs = []
    for m in MODELS:
        for c in TR:
            n01 = n10 = npairs = 0
            for p in sorted(d07[(d07.model == m)].pr_id.unique()):
                if d07[(d07.model == m) & (d07.pr_id == p) & (d07.condition == c)].noop.any():
                    continue
                o = [y for y in d07[(d07.model == m) & (d07.pr_id == p) & (d07.condition == "orig")].y if y >= 0]
                v = [y for y in d07[(d07.model == m) & (d07.pr_id == p) & (d07.condition == c)].y if y >= 0]
                for a in o:
                    for b in v:
                        npairs += 1
                        n01 += int(a == 0 and b == 1)
                        n10 += int(a == 1 and b == 0)
            dirs.append({"model": m, "cond": c, "pairs": npairs, "flip_01": n01, "flip_10": n10,
                         "share_01": n01 / (n01 + n10) if (n01 + n10) else float("nan")})
    ddf = pd.DataFrame(dirs)
    ddf.to_csv(OUT / "flip_direction.csv", index=False)
    write_tex("tab_direction", "\n".join(
        f"{SHORT[r.model] if r.cond == 'T1p' else ''} & {LABEL[r.cond]} & {r.pairs} & {r.flip_01} & {r.flip_10} & {pct(r.share_01, 0)}\\% \\\\"
        + (r"\midrule" if (r.model == list(MODELS)[0] and r.cond == "T4") else "") for r in ddf.itertuples()))

    # ------------------------------------------------------------ H3: dose-response
    print("H3 ...", flush=True)
    h3 = []
    for m in MODELS:
        rows = []
        for c in TR:
            for p in sorted(d07[d07.model == m].pr_id.unique()):
                if (p, c) not in dose:
                    continue
                o = [y for y in d07[(d07.model == m) & (d07.pr_id == p) & (d07.condition == "orig")].y if y >= 0]
                vv = d07[(d07.model == m) & (d07.pr_id == p) & (d07.condition == c) & (d07.y >= 0)]
                for a in o:
                    for b, pt in zip(vv.y, vv.ptok):
                        rows.append({"pr_id": p, "cond": c, "flip": int(a != b), "ld": math.log1p(dose[(p, c)]), "ptok": pt})
        dd = pd.DataFrame(rows)
        dd.to_csv(OUT / f"dose_pairs_{MODELS[m]}.csv", index=False)
        dd["zlp"] = (np.log(dd.ptok.astype(float)) - np.log(dd.ptok.astype(float)).mean()) / np.log(dd.ptok.astype(float)).std()
        for spec, cols, extra in (("pooled", ["ld", "zlp"], None), ("within-transform", ["ld", "zlp"], "cond")):
            X = dd[cols].copy()
            if extra:
                X = pd.concat([X, pd.get_dummies(dd[extra], drop_first=True, dtype=float)], axis=1)
            X = sm.add_constant(X, has_constant="add")
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                fit = sm.GEE(dd.flip.astype(float), X, groups=dd.pr_id.astype(str), family=families.Binomial(),
                             cov_struct=cov_struct.Exchangeable()).fit(maxiter=200)
            h3.append({"model": m, "spec": spec, "beta": float(fit.params["ld"]), "se": float(fit.bse["ld"]),
                       "p": float(fit.pvalues["ld"]), "n_pairs": len(dd), "n_prs": dd.pr_id.nunique()})
    h3 = pd.DataFrame(h3)
    h3.to_csv(OUT / "h3_dose.csv", index=False)
    write_tex("tab_h3", "\n".join(
        f"{SHORT[r.model]} & {r.spec} & {r.n_pairs} & {r.n_prs} & {r.beta:+.3f} ({r.se:.3f}) & {pfmt(r.p)} \\\\".replace("-0.", "$-$0.") for r in h3.itertuples()))
    for r in h3.itertuples():
        k = f"h3_{SHORT[r.model].replace('-', '').replace('3', '').lower()}_{'pool' if r.spec == 'pooled' else 'within'}"
        NUM[f"{k}_b"], NUM[f"{k}_p"] = r.beta, r.p

    # ------------------------------------------------------------ controls (tau = 0)
    print("controls ...", flush=True)
    ctr = []
    for m in MODELS:
        s0 = df[(df.model == m) & (df.temperature == 0.0)]
        orig0 = s0[(s0.condition == "orig") & (s0.pv == "p1") & (~s0.posctrl) & (s0.rep == 0)]
        nn = s0[(s0.condition == "N") & (s0.pv == "p1")]
        pc = s0[(s0.condition == "orig") & s0.posctrl]
        p2o = s0[(s0.condition == "orig") & (s0.pv == "p2_sensitivity")]
        p1_30 = orig0[orig0.pr_id.isin(p2o.pr_id)]
        def rate(x):
            v = x[x.y >= 0].y
            return (float(v.mean()), int(len(v))) if len(v) else (float("nan"), 0)
        rN, nN = rate(nn)
        rO, nO = rate(orig0)
        rP, nP = rate(pc)
        r2, n2 = rate(p2o)
        r1, n1 = rate(p1_30)
        # paired comparison on PRs where N and orig both valid: McNemar-like discordance
        mg = nn[nn.y >= 0].merge(orig0[orig0.y >= 0], on="pr_id", suffixes=("_n", "_o"))
        det_gain = float(((mg.y_n == 1) & (mg.y_o == 0)).mean()) if len(mg) else float("nan")
        # agreement P1 vs P2 on the same PRs
        mg2 = p2o[p2o.y >= 0].merge(p1_30[p1_30.y >= 0], on="pr_id", suffixes=("_2", "_1"))
        agree = float((mg2.y_2 == mg2.y_1).mean()) if len(mg2) else float("nan")
        ctr.append({"model": m, "fp_orig_tau0": rO, "n_orig": nO, "N_detect": rN, "n_N": nN, "pos_ctrl_rate": rP,
                    "n_pos": nP, "P2_fp": r2, "P1_fp_same30": r1, "n_P2": n2, "P1P2_agree": agree, "n_agree": len(mg2),
                    "N_minus_orig_paired": float(((mg.y_n) - (mg.y_o)).mean()) if len(mg) else float("nan")})
    cdf = pd.DataFrame(ctr)
    cdf.to_csv(OUT / "controls.csv", index=False)
    write_tex("tab_controls", "\n".join(
        f"{SHORT[r.model]} & {pct(r.fp_orig_tau0)} ({r.n_orig}) & {pct(r.N_detect)} ({r.n_N}) & {pct(r.pos_ctrl_rate)} ({r.n_pos}) & "
        f"{pct(r.P1_fp_same30)} / {pct(r.P2_fp)} ({r.n_P2}) & {pct(r.P1P2_agree, 0)}\\% \\\\" for r in cdf.itertuples()))
    for r in cdf.itertuples():
        k = SHORT[r.model].replace("-", "").replace("3", "").lower()
        NUM[f"ctr_N_{k}"], NUM[f"ctr_fp0_{k}"], NUM[f"ctr_pos_{k}"] = r.N_detect, r.fp_orig_tau0, r.pos_ctrl_rate
        NUM[f"ctr_p1_{k}"], NUM[f"ctr_p2_{k}"], NUM[f"ctr_agree_{k}"] = r.P1_fp_same30, r.P2_fp, r.P1P2_agree

    # ------------------------------------------------------------ sensitivity analyses (tau = 0.7, applied-only)
    print("sensitivity ...", flush=True)
    sens = []

    def add(label, t):
        for _, r in t.iterrows():
            sens.append({"analysis": label, "model": r.model, "cond": r.cond, "n_prs": r.n_prs, "E": r.mean_E,
                         "lo": r.ci_low, "hi": r.ci_high, "class": r["class"]})

    add("Primary (all applied variants)", t_app)
    # alternative y definitions (PLAN 13.8): verified to coincide because no reply was inconsistent
    n_inc = int(df[(df.pv == "p1") & (~df.posctrl)].inconsistent.sum())
    a_v = per_pr(df, ycol="y_verdict")
    a_b = per_pr(df, ycol="y_block")
    a_x = per_pr(df, ycol="y_excl")
    same = all(np.allclose(pp_app.sort_values(["model", "cond", "pr_id"]).E.to_numpy(),
                           z.sort_values(["model", "cond", "pr_id"]).E.to_numpy()) for z in (a_v, a_b, a_x))
    NUM["n_inconsistent"] = n_inc
    NUM["ydef_identical"] = "yes" if same else "no"
    # length restriction: |prompt tokens variant / orig - 1| <= 2 %
    mp = d07[d07.ptok.notna()].groupby(["model", "pr_id", "condition"])["ptok"].mean().to_dict()
    keep = set()
    for (m, p, c), v in mp.items():
        if c in TR and (m, p, "orig") in mp and abs(v / mp[(m, p, "orig")] - 1) <= 0.02:
            keep.add((m, p, c))
    add("Prompt length within $\\pm$2\\%", summarize(per_pr(df, restrict=keep), N_BOOT_SENS, holm=False))
    # seed coupling: orig run k and variant run k share a seed. 'diff-seed' X uses only pairs with k != k' (same
    # pair structure as B); no-op variants (identical prompt) are a negative control that must give E = 0 there.
    def per_pr_seed(mode, noop_only=False, applied=True, transforms=TR):
        dd = d07.assign(yy=d07.y.where(d07.y >= 0))
        pv_ = dd.pivot_table(index=["model", "pr_id", "condition"], columns="seed", values="yy", aggfunc="first")
        nm = dd[dd.condition.isin(transforms)].groupby(["model", "pr_id", "condition"])["noop"].any().to_dict()
        rows_ = []
        for m in MODELS:
            for c in transforms:
                for p in sorted(dd[dd.model == m].pr_id.unique()):
                    isn = nm.get((m, p, c), False)
                    if noop_only and not isn:
                        continue
                    if applied and isn:
                        continue
                    if (m, p, "orig") not in pv_.index or (m, p, c) not in pv_.index:
                        continue
                    o = pv_.loc[(m, p, "orig")].reindex(SEEDS).to_numpy(float)
                    v = pv_.loc[(m, p, c)].reindex(SEEDS).to_numpy(float)
                    b = an.pairwise_baseline_flip([y for y in o if not np.isnan(y)])
                    if b is None:
                        continue
                    fl = [(o[i] != v[j]) for i in range(5) for j in range(5)
                          if not np.isnan(o[i]) and not np.isnan(v[j]) and (mode == "all" or i != j)]
                    if not fl:
                        continue
                    rows_.append({"model": m, "tau": 0.7, "cond": c, "pr_id": p, "B": b, "X": float(np.mean(fl)),
                                  "E": float(np.mean(fl)) - b})
        return pd.DataFrame(rows_)

    pp_diff = per_pr_seed("diff")
    t_diff = summarize(pp_diff, N_BOOT_SENS, holm=False)
    add("Different-seed pairs only", t_diff)
    t_diff.to_csv(OUT / "primary_diffseed_tau07.csv", index=False)
    neg_rows = []
    for m in MODELS:
        for c in TR:
            ra = summarize(per_pr_seed("all", noop_only=True, applied=False, transforms=(c,)), N_BOOT_SENS, holm=False)
            rd = summarize(per_pr_seed("diff", noop_only=True, applied=False, transforms=(c,)), N_BOOT_SENS, holm=False)
            ra = ra[ra.model == m]
            rd = rd[rd.model == m]
            if ra.empty or rd.empty:
                continue
            neg_rows.append({"model": m, "cond": c, "n_noop_prs": int(ra.iloc[0].n_prs),
                             "E_all": ra.iloc[0].mean_E, "E_all_lo": ra.iloc[0].ci_low, "E_all_hi": ra.iloc[0].ci_high,
                             "E_diff": rd.iloc[0].mean_E, "E_diff_lo": rd.iloc[0].ci_low, "E_diff_hi": rd.iloc[0].ci_high})
    negdf = pd.DataFrame(neg_rows)
    negdf.to_csv(OUT / "noop_negative_control.csv", index=False)
    write_tex("tab_negctrl", "\n".join(
        f"{SHORT[r.model] if r.cond == 'T1p' else ''} & {LABEL[r.cond]} & {r.n_noop_prs} & {pct(r.E_all)} [{pct(r.E_all_lo)}, {pct(r.E_all_hi)}] & "
        f"{pct(r.E_diff)} [{pct(r.E_diff_lo)}, {pct(r.E_diff_hi)}] \\\\" + (r"\midrule" if (r.model == list(MODELS)[0] and r.cond == "T4") else "")
        for r in negdf.itertuples()))
    # same-seed coupling (applied variants): flip rate of matched-seed pairs vs different-seed pairs
    cpl = []
    dd0 = d07.assign(yy=d07.y.where(d07.y >= 0))
    pv0 = dd0.pivot_table(index=["model", "pr_id", "condition"], columns="seed", values="yy", aggfunc="first")
    nm0 = dd0[dd0.condition.isin(TR)].groupby(["model", "pr_id", "condition"])["noop"].any().to_dict()
    for m in MODELS:
        same, diffp = [], []
        for c in TR:
            for p in sorted(dd0[dd0.model == m].pr_id.unique()):
                if nm0.get((m, p, c), True) or (m, p, "orig") not in pv0.index or (m, p, c) not in pv0.index:
                    continue
                o = pv0.loc[(m, p, "orig")].reindex(SEEDS).to_numpy(float)
                v = pv0.loc[(m, p, c)].reindex(SEEDS).to_numpy(float)
                for i in range(5):
                    for j in range(5):
                        if not np.isnan(o[i]) and not np.isnan(v[j]):
                            (same if i == j else diffp).append(float(o[i] != v[j]))
        cpl.append({"model": m, "same_seed_flip": float(np.mean(same)), "diff_seed_flip": float(np.mean(diffp)),
                    "n_same": len(same), "n_diff": len(diffp)})
        k = SHORT[m].replace("-", "").replace("3", "").lower()
        NUM[f"cpl_same_{k}"], NUM[f"cpl_diff_{k}"] = cpl[-1]["same_seed_flip"], cpl[-1]["diff_seed_flip"]
    pd.DataFrame(cpl).to_csv(OUT / "seed_coupling.csv", index=False)
    for t_, nm_ in ((t_diff, "dsd"),):
        for _, r in t_.iterrows():
            k = f"{nm_}_{SHORT[r.model].replace('-', '').replace('3', '').lower()}_{r.cond}"
            NUM[f"{k}_E"], NUM[f"{k}_lo"], NUM[f"{k}_hi"], NUM[f"{k}_n"] = r.mean_E, r.ci_low, r.ci_high, int(r.n_prs)
    # post-hoc full-file audit of T2-T4 (13_audit_t2_t4.py): drop variants that are not AST-equivalent
    aud = pd.read_csv(OUT / "t2t4_audit.csv")
    aud_status = {(r.pr_id, r.cond): r.status for r in aud.itertuples()}
    bad_status = {"not_equivalent", "class_level_annotation", "line_count_changed"}
    keep_audit = {(m, p, c) for m in MODELS for p in corpus.instance_id for c in TR
                  if c == "T1p" or aud_status.get((p, c)) not in bad_status}
    keep_strict = {(m, p, c) for m in MODELS for p in corpus.instance_id for c in TR
                   if c == "T1p" or aud_status.get((p, c)) == "equivalent"}
    add("Without non-equivalent variants (audit)", summarize(per_pr(df, restrict=keep_audit), N_BOOT_SENS, holm=False))
    add("Fully verified variants only (audit)", summarize(per_pr(df, restrict=keep_strict), N_BOOT_SENS, holm=False))
    arows = []
    for c in ("T2", "T3", "T4"):
        s = aud[aud.cond == c]
        cnt = s.status.value_counts()
        appl = int((s.status != "no_op").sum())
        arows.append({"cond": c, "applied": appl, "equivalent": int(cnt.get("equivalent", 0)),
                      "partial": int(cnt.get("equivalent_partial", 0)), "not_equivalent": int(cnt.get("not_equivalent", 0)),
                      "class_ann": int(cnt.get("class_level_annotation", 0)), "unverifiable": int(cnt.get("unverifiable", 0))})
        for k in ("equivalent", "partial", "not_equivalent", "class_ann", "unverifiable", "applied"):
            NUM[f"aud_{c}_{k}"] = arows[-1][k]
    adf = pd.DataFrame(arows)
    adf.to_csv(OUT / "t2t4_audit_summary.csv", index=False)
    write_tex("tab_audit", "\n".join(
        f"{LABEL[r.cond]} & {r.applied} & {r.equivalent} & {r.partial} & {r.not_equivalent + r.class_ann} & {r.unverifiable} \\\\"
        for r in adf.itertuples()))
    # leave-one-repo-out
    loro = []
    for repo in sorted(set(repo_of.values())):
        rest = {k for k in set((m, p, c) for m in MODELS for p in corpus.instance_id for c in TR) if repo_of[k[1]] != repo}
        t = summarize(per_pr(df, restrict=rest), 2000, holm=False)
        for _, r in t.iterrows():
            loro.append({"dropped": repo, "model": r.model, "cond": r.cond, "E": r.mean_E, "lo": r.ci_low, "hi": r.ci_high})
    loro = pd.DataFrame(loro)
    loro.to_csv(OUT / "loro.csv", index=False)
    sdf = pd.DataFrame(sens)
    sdf.to_csv(OUT / "sensitivity.csv", index=False)
    ver = sdf[sdf.analysis == "Fully verified variants only (audit)"]
    prow2 = []
    for m_ in MODELS:
        first = True
        for c_ in TR:
            r_ = t_app[(t_app.model == m_) & (t_app.cond == c_)].iloc[0]
            i_ = t_itt[(t_itt.model == m_) & (t_itt.cond == c_)].iloc[0]
            v_ = ver[(ver.model == m_) & (ver.cond == c_)].iloc[0]
            ph = pfmt(perm[(perm.model == m_) & (perm.cond == c_)].iloc[0].p_perm_E_holm) if perm is not None else "--"
            mm = rf"\multirow{{4}}{{*}}{{{SHORT[m_]}}}" if first else ""
            first = False
            prow2.append(f"{mm} & {LABEL[c_]} & {int(r_.n_prs)} & {pct(r_.mean_B)} & {pct(r_.mean_X)} & {pct(r_.mean_E)} [{pct(r_.ci_low)}, {pct(r_.ci_high)}] & "
                         f"{pholm(r_.p_holm)} & {ph} & {CLS[r_['class']]} & {pct(i_.mean_E)} [{pct(i_.ci_low)}, {pct(i_.ci_high)}] & {pct(v_.E)} [{pct(v_.lo)}, {pct(v_.hi)}] ({int(v_.n_prs)}) \\\\")
        prow2.append(r"\midrule" if m_ == list(MODELS)[0] else "")
    write_tex("tab_primary", "\n".join(prow2))
    srows = []
    for m in MODELS:
        for c in TR:
            for a in sdf.analysis.unique():
                r = sdf[(sdf.model == m) & (sdf.cond == c) & (sdf.analysis == a)]
                if r.empty:
                    continue
                r = r.iloc[0]
                srows.append(f"{SHORT[m] if (c == 'T1p' and a == sdf.analysis.iloc[0]) else ''} & {LABEL[c] if a == sdf.analysis.iloc[0] else ''} & {a} & "
                             f"{int(r.n_prs)} & {pct(r.E)} [{pct(r.lo)}, {pct(r.hi)}] & {CLS[r['class']]} \\\\")
            srows.append(r"\midrule" if not (m == list(MODELS)[-1] and c == TR[-1]) else "")
    write_tex("tab_sens", "\n".join(srows))
    lr = []
    for m in MODELS:
        for c in TR:
            s = loro[(loro.model == m) & (loro.cond == c)]
            full = t_app[(t_app.model == m) & (t_app.cond == c)].iloc[0]
            lr.append(f"{SHORT[m] if c == 'T1p' else ''} & {LABEL[c]} & {pct(full.mean_E)} & {pct(s.E.min())} to {pct(s.E.max())} & "
                      f"{int((s.lo > 0).sum())}/{len(s)} \\\\" + (r"\midrule" if (m == list(MODELS)[0] and c == "T4") else ""))
    write_tex("tab_loro", "\n".join(lr))

    # worst-case bounds (run-level, tau=0.7, applied-only)
    wc = []
    piv = d07.assign(yy=d07.y.where(d07.y >= 0)).pivot_table(index=["model", "pr_id", "condition"], columns="seed", values="yy", aggfunc="first")
    for m in MODELS:
        for c in TR:
            elo, ehi, mis_o, mis_v = [], [], 0, 0
            for p in sorted(d07[d07.model == m].pr_id.unique()):
                if d07[(d07.model == m) & (d07.pr_id == p) & (d07.condition == c)].noop.any():
                    continue
                if (m, p, "orig") not in piv.index or (m, p, c) not in piv.index:
                    continue
                o = piv.loc[(m, p, "orig")].reindex(SEEDS).to_numpy(float)
                v = piv.loc[(m, p, c)].reindex(SEEDS).to_numpy(float)
                mis_o += int(np.isnan(o).sum())
                mis_v += int(np.isnan(v).sum())
                bf = bu = 0
                for i in range(5):
                    for j in range(i + 1, 5):
                        if np.isnan(o[i]) or np.isnan(o[j]):
                            bu += 1
                        else:
                            bf += int(o[i] != o[j])
                xf = xu = 0
                for i in range(5):
                    for j in range(5):
                        if np.isnan(o[i]) or np.isnan(v[j]):
                            xu += 1
                        else:
                            xf += int(o[i] != v[j])
                elo.append(xf / 25 - (bf + bu) / 10)
                ehi.append((xf + xu) / 25 - bf / 10)
            a, alo, _ = ci_mean(elo)
            b, _, bhi = ci_mean(ehi)
            wc.append({"model": m, "cond": c, "n_prs": len(elo), "E_low": a, "E_low_ci": alo, "E_high": b, "E_high_ci": bhi,
                       "missing_orig": mis_o, "missing_var": mis_v})
    wcd = pd.DataFrame(wc)
    wcd.to_csv(OUT / "worst_case.csv", index=False)
    write_tex("tab_wc", "\n".join(
        f"{SHORT[r.model] if r.cond == 'T1p' else ''} & {LABEL[r.cond]} & {r.n_prs} & {pct(r.E_low)} & {pct(r.E_high)} & "
        f"[{pct(r.E_low_ci)}, {pct(r.E_high_ci)}] \\\\" + (r"\midrule" if (r.model == list(MODELS)[0] and r.cond == "T4") else "")
        for r in wcd.itertuples()))

    # ------------------------------------------------------------ old T1 vs T1' (cost of an unverified transformer)
    print("old T1 ...", flush=True)
    old_app = summarize(per_pr(df, transforms=("T1",), applied=True), holm=False)
    old_itt = summarize(per_pr(df, transforms=("T1",), applied=False), holm=False)
    old_app.to_csv(OUT / "oldT1_applied.csv", index=False)
    rows = []
    for m in MODELS:
        o = old_app[old_app.model == m].iloc[0]
        n = t_app[(t_app.model == m) & (t_app.cond == "T1p")].iloc[0]
        rows.append(f"{SHORT[m]} & {int(o.n_prs)} & {pct(o.mean_E)} [{pct(o.ci_low)}, {pct(o.ci_high)}] & "
                    f"{int(n.n_prs)} & {pct(n.mean_E)} [{pct(n.ci_low)}, {pct(n.ci_high)}] \\\\")
        k = SHORT[m].replace("-", "").replace("3", "").lower()
        NUM[f"old_{k}_E"], NUM[f"old_{k}_lo"], NUM[f"old_{k}_hi"], NUM[f"old_{k}_n"] = o.mean_E, o.ci_low, o.ci_high, int(o.n_prs)
    write_tex("tab_oldt1", "\n".join(rows))

    # ============================================================ figures
    print("figures ...", flush=True)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "serif", "font.size": 8.5, "axes.spines.top": False, "axes.spines.right": False,
                         "pdf.fonttype": 42, "axes.linewidth": 0.7})
    BLUE, ORANGE, GREY = "#0072B2", "#D55E00", "#7f7f7f"

    # F2 forest
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.7), sharey=True)
    for ax, m in zip(axes, MODELS):
        ax.axvspan(-5, 5, color="#e8e8e8", zorder=0)
        ax.axvline(0, color="k", lw=0.7)
        for i, c in enumerate(TR):
            a = t_app[(t_app.model == m) & (t_app.cond == c)].iloc[0]
            b = t_itt[(t_itt.model == m) & (t_itt.cond == c)].iloc[0]
            y = len(TR) - 1 - i
            ax.errorbar(100 * a.mean_E, y + 0.12, xerr=[[100 * (a.mean_E - a.ci_low)], [100 * (a.ci_high - a.mean_E)]],
                        fmt="o", color=BLUE, ms=4.5, capsize=2, lw=1.2, label="Applied variants only (primary)" if i == 0 else None)
            ax.errorbar(100 * b.mean_E, y - 0.18, xerr=[[100 * (b.mean_E - b.ci_low)], [100 * (b.ci_high - b.mean_E)]],
                        fmt="s", color=ORANGE, ms=3.5, capsize=2, lw=1.0, mfc="white", label="All 200 PRs (diluted)" if i == 0 else None)
            ax.text(-7.7, y + 0.12, f"n={int(a.n_prs)}", va="center", ha="left", fontsize=6.5, color=BLUE)
        ax.set_yticks(range(len(TR)))
        ax.set_yticklabels([LABEL[c] for c in TR][::-1])
        ax.set_xlim(-8, 17)
        ax.set_title(SHORT[m], fontsize=9)
        ax.set_xlabel("Excess flip $E = X - B$ (percentage points)")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=2, fontsize=7, frameon=False)
    fig.tight_layout(rect=[0, 0.09, 1, 1])
    fig.savefig(FIG / "fig_forest.pdf")
    fig.savefig(FIG / "fig_forest.png", dpi=200)
    plt.close(fig)

    # F3 noise vs transformation flip
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.6), sharey=True)
    for ax, m in zip(axes, MODELS):
        xs = np.arange(len(TR))
        for i, c in enumerate(TR):
            s = pp_app[(pp_app.model == m) & (pp_app.cond == c)]
            bm, blo, bhi = ci_mean(s.B)
            xm, xlo, xhi = ci_mean(s.X)
            ax.bar(i - 0.2, 100 * bm, 0.38, color=GREY, label="Baseline $B$ (orig vs orig)" if i == 0 else None,
                   yerr=[[100 * (bm - blo)], [100 * (bhi - bm)]], capsize=2, error_kw={"lw": 0.9})
            ax.bar(i + 0.2, 100 * xm, 0.38, color=BLUE, hatch="//", edgecolor="white", linewidth=0.4, label="Transformation $X$ (orig vs variant)" if i == 0 else None,
                   yerr=[[100 * (xm - xlo)], [100 * (xhi - xm)]], capsize=2, error_kw={"lw": 0.9})
        ax.set_xticks(xs)
        ax.set_xticklabels([LABEL[c] for c in TR])
        ax.set_title(SHORT[m], fontsize=9)
    axes[0].set_ylabel("Pairwise verdict flip rate (%)")
    axes[0].legend(fontsize=6.5, frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(FIG / "fig_noise.pdf")
    fig.savefig(FIG / "fig_noise.png", dpi=200)
    plt.close(fig)

    # F4 PR-level stability
    fig, ax = plt.subplots(figsize=(3.4, 2.5))
    bins = np.linspace(-0.1, 1.1, 7)
    for off, m, col in ((-0.17, "qwen3-coder:latest", BLUE), (0.17, "gpt-oss:20b", ORANGE)):
        s = stab[stab.model == m].frac_rc
        h = [np.mean(np.isclose(s, v)) * 100 for v in (0, .2, .4, .6, .8, 1)]
        ax.bar(np.arange(6) + off, h, 0.34, color=col, label=SHORT[m], hatch=("//" if m == "gpt-oss:20b" else ""), edgecolor="white", linewidth=0.4)
    ax.set_xticks(range(6))
    ax.set_xticklabels(["0/5", "1/5", "2/5", "3/5", "4/5", "5/5"])
    ax.set_xlabel("Original runs (of 5) that block the PR")
    ax.set_ylabel("PRs (%)")
    ax.legend(fontsize=7, frameon=False)
    fig.tight_layout()
    fig.savefig(FIG / "fig_stability.pdf")
    fig.savefig(FIG / "fig_stability.png", dpi=200)
    plt.close(fig)

    # F5 old T1 vs T1'
    fig, ax = plt.subplots(figsize=(3.4, 2.3))
    ax.axvspan(-5, 5, color="#e8e8e8", zorder=0)
    ax.axvline(0, color="k", lw=0.7)
    for i, m in enumerate(MODELS):
        o = old_app[old_app.model == m].iloc[0]
        n = t_app[(t_app.model == m) & (t_app.cond == "T1p")].iloc[0]
        y = len(MODELS) - 1 - i
        ax.errorbar(100 * o.mean_E, y + 0.13, xerr=[[100 * (o.mean_E - o.ci_low)], [100 * (o.ci_high - o.mean_E)]],
                    fmt="s", color=ORANGE, mfc="white", ms=4, capsize=2, label="T1 (defective)" if i == 0 else None)
        ax.errorbar(100 * n.mean_E, y - 0.13, xerr=[[100 * (n.mean_E - n.ci_low)], [100 * (n.ci_high - n.mean_E)]],
                    fmt="o", color=BLUE, ms=4.5, capsize=2, label="T1′ (scope-aware)" if i == 0 else None)
    ax.set_yticks(range(len(MODELS)))
    ax.set_yticklabels([SHORT[m] for m in MODELS][::-1])
    ax.set_xlabel("Excess flip $E$ (percentage points)")
    ax.set_xlim(-6, 24)
    ax.legend(fontsize=7, frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2)
    fig.tight_layout()
    fig.savefig(FIG / "fig_t1defect.pdf")
    fig.savefig(FIG / "fig_t1defect.png", dpi=200)
    plt.close(fig)

    # F6 dose-response (binned)
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.5), sharey=True)
    for ax, m in zip(axes, MODELS):
        dd = pd.read_csv(OUT / f"dose_pairs_{MODELS[m]}.csv")
        dd["bin"] = pd.qcut(dd.ld, 5, duplicates="drop")
        g = dd.groupby("bin", observed=True)
        xs = g.ld.mean()
        ys, lo, hi = [], [], []
        for k, s in g:
            pr = s.groupby("pr_id").flip.mean()
            a, b, c = ci_mean(pr.to_numpy(), 2000)
            ys.append(a); lo.append(b); hi.append(c)
        ys, lo, hi = map(np.array, (ys, lo, hi))
        ax.errorbar(xs, 100 * ys, yerr=[100 * (ys - lo), 100 * (hi - ys)], fmt="o-", color=BLUE, ms=4, capsize=2, lw=1.1)
        ax.set_title(SHORT[m], fontsize=9)
        ax.set_xlabel("$\\ln(1+\\Delta)$, token edit distance of variant")
    axes[0].set_ylabel("Flip rate, orig vs variant (%)")
    fig.tight_layout()
    fig.savefig(FIG / "fig_dose.pdf")
    fig.savefig(FIG / "fig_dose.png", dpi=200)
    plt.close(fig)

    # ------------------------------------------------------------ export numbers
    def clean(v):
        if isinstance(v, (np.floating, float)):
            return None if (isinstance(v, float) and math.isnan(v)) else float(v)
        if isinstance(v, (np.integer,)):
            return int(v)
        return v
    json.dump({k: clean(v) for k, v in NUM.items()}, open(OUT / "numbers.json", "w", encoding="utf-8"), indent=1)
    # LaTeX macros (digits are not allowed in control sequences -> spelled out)
    spell = {"0": "Zero", "1": "One", "2": "Two", "3": "Three", "4": "Four", "5": "Five", "6": "Six", "7": "Seven",
             "8": "Eight", "9": "Nine", "_": "", "'": "p"}
    mac = []
    for k, v in NUM.items():
        v = clean(v)
        if v is None:
            continue
        name = "n" + "".join(spell.get(ch, ch) for ch in k)
        if isinstance(v, str):
            val = v
        elif k.endswith("_ph"):
            val = pholm(v)
        elif k.endswith("_p"):
            val = pfmt(v)
        elif k.endswith("_or") or k.endswith("_b"):
            val = (f"{v:.2f}" if k.endswith("_or") else f"{v:+.3f}").replace("-", "$-$")
        elif isinstance(v, int):
            val = f"{v:,}".replace(",", "\\,") if v >= 10000 else str(v)
        elif abs(v) <= 1.0001 and not k.startswith(("lines", "otok", "ptok", "files")):
            val = pct(v)
        else:
            val = f"{v:.0f}"
        mac.append(f"\\newcommand{{\\{name}}}{{{val}}}")
    (ROOT / "paper" / "numbers.tex").write_text("\n".join(mac) + "\n", encoding="utf-8")
    print("done.", flush=True)


if __name__ == "__main__":
    main()
