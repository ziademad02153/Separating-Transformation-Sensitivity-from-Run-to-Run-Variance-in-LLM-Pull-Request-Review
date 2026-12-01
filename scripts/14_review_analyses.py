"""
14_review_analyses.py — Additional, post hoc robustness and diagnostic analyses added before submission (DEV-012).

Everything here is exploratory/robustness analysis on the existing runs; nothing in runs/ or in the pre-registered
tables is modified.  Outputs: results/review/*.csv, paper/tables/rv_*.tex, paper/numbers_review.tex.
"""
from __future__ import annotations

import importlib
import json
import math
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.genmod.cov_struct as cov_struct
import statsmodels.genmod.families as families
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
m12 = importlib.import_module("scripts.12_paper_analysis")
an = m12.an
mk = importlib.import_module("scripts.04b_make_t1_prime")

OUT = ROOT / "results" / "review"
OUT.mkdir(parents=True, exist_ok=True)
TEX = ROOT / "paper" / "tables"
TEX.mkdir(parents=True, exist_ok=True)
MODELS = m12.MODELS
SHORT = m12.SHORT
TR = m12.TR
LABEL = m12.LABEL
SEEDS = m12.SEEDS
RNG = np.random.default_rng(20261201)
NPERM = 10000
NUM: dict = {}


def pct(x, d=1):
    return m12.pct(x, d)


def pf(p):
    return m12.pfmt(p)


def write_tex(name, rows):
    m12.TEX = TEX
    m12.write_tex(name, "\n".join(rows))


def key(m):
    return SHORT[m].replace("-", "").replace("3", "").lower()


# ------------------------------------------------------------------------------------------ data
print("loading ...", flush=True)
jobs, runs = m12.load()
df = m12.build_df(jobs, runs)
d07 = df[(df.pv == "p1") & (~df.posctrl) & (df.temperature == 0.7)].copy()
piv = d07.assign(yy=d07.y.where(d07.y >= 0)).pivot_table(index=["model", "pr_id", "condition"], columns="seed",
                                                          values="yy", aggfunc="first")
noop = d07[d07.condition.isin(TR + ("T1",))].groupby(["model", "pr_id", "condition"])["noop"].any().to_dict()
prs = sorted(d07.pr_id.unique())
meta = {p: json.loads((ROOT / "data/variants" / p / "meta.json").read_text(encoding="utf-8")) for p in prs}
sel = {json.loads(l)["instance_id"]: json.loads(l) for l in open(ROOT / "data/manifest/selected_prs.jsonl", encoding="utf-8")}
created = {}
for l in open(ROOT / "SWRench/data/swr_datasets_d5c5.jsonl", encoding="utf-8"):
    d = json.loads(l)
    created[d["instance_id"]] = d["created_at"][:4]


def counts(m, c, applied=True, restrict=None):
    """per-PR (pr, n_o, o1, n_v, v1) for the cell, complete-case rules of the pre-registered analysis."""
    rows = []
    for p in prs:
        if (m, p, "orig") not in piv.index or (m, p, c) not in piv.index:
            continue
        if applied and noop.get((m, p, c), False):
            continue
        if restrict is not None and p not in restrict:
            continue
        o = piv.loc[(m, p, "orig")].reindex(SEEDS).to_numpy(float)
        v = piv.loc[(m, p, c)].reindex(SEEDS).to_numpy(float)
        o = o[~np.isnan(o)]
        v = v[~np.isnan(v)]
        if len(o) < 2 or len(v) < 1:
            continue
        rows.append((p, len(o), int(o.sum()), len(v), int(v.sum())))
    return pd.DataFrame(rows, columns=["pr", "no", "o1", "nv", "v1"])


def stat_arrays(no, o1, nv, v1):
    B = o1 * (no - o1) / (no * (no - 1) / 2.0)
    X = (o1 * (nv - v1) + v1 * (no - o1)) / (no * nv)
    D = v1 / nv - o1 / no
    return X - B, D, np.abs(D), B, X


def perm_null(cnt, nperm=NPERM):
    """Exact within-PR exchangeability: relabel the pooled runs of each PR at random (hypergeometric)."""
    no, nv = cnt.no.to_numpy(), cnt.nv.to_numpy()
    k = (cnt.o1 + cnt.v1).to_numpy()
    N = no + nv
    o1p = RNG.hypergeometric(k[None, :], (N - k)[None, :], no[None, :], size=(nperm, len(cnt)))
    v1p = k[None, :] - o1p
    E, D, AD, _, _ = stat_arrays(no[None, :], o1p, nv[None, :], v1p)
    return E.mean(axis=1), D.mean(axis=1), AD.mean(axis=1)


def bca(values):
    values = np.asarray(values, float)
    if len(values) < 3 or np.allclose(values, values[0]):
        return float("nan"), float("nan")
    try:
        r = stats.bootstrap((values,), np.mean, confidence_level=0.95, method="BCa", n_resamples=10000,
                            random_state=np.random.default_rng(42))
        return float(r.confidence_interval.low), float(r.confidence_interval.high)
    except Exception:
        return float("nan"), float("nan")


# ------------------------------------------------------------------------------------------ 1+2: estimand, permutation
print("permutation tests ...", flush=True)
perm_rows = []
cnt_cache = {}
for m in MODELS:
    for c in TR:
        cnt = counts(m, c)
        cnt_cache[(m, c)] = cnt
        E, D, AD, B, X = stat_arrays(cnt.no.to_numpy(), cnt.o1.to_numpy(), cnt.nv.to_numpy(), cnt.v1.to_numpy())
        nE, nD, nAD = perm_null(cnt)
        oE, oD, oAD = E.mean(), D.mean(), AD.mean()
        pE = (1 + np.sum(np.abs(nE) >= abs(oE) - 1e-12)) / (NPERM + 1)
        pD = (1 + np.sum(np.abs(nD) >= abs(oD) - 1e-12)) / (NPERM + 1)
        pAD = (1 + np.sum(nAD >= oAD - 1e-12)) / (NPERM + 1)
        lo, hi = bca(E)
        mean_o = (cnt.o1 / cnt.no).mean()
        perm_rows.append({"model": m, "cond": c, "n_prs": len(cnt), "E": oE, "E_bca_lo": lo, "E_bca_hi": hi, "p_perm_E": pE,
                          "D_signed": oD, "p_perm_D": pD, "absD": oAD, "absD_null": nAD.mean(), "absD_excess": oAD - nAD.mean(),
                          "p_perm_absD": pAD, "mean_p_o": mean_o, "attenuation_1_minus_2p": 1 - 2 * mean_o})
pdf = pd.DataFrame(perm_rows)
for col in ("p_perm_E", "p_perm_D", "p_perm_absD"):
    pdf[col + "_holm"] = an.holm_bonferroni(pdf[col].tolist())
pdf.to_csv(OUT / "permutation_tests.csv", index=False)
write_tex("rv_perm", [
    f"{SHORT[r.model] if r.cond == 'T1p' else ''} & {LABEL[r.cond]} & {r.n_prs} & {pct(r.E)} [{pct(r.E_bca_lo)}, {pct(r.E_bca_hi)}] & "
    f"{pf(r.p_perm_E_holm)} & {pct(r.D_signed)} & {pf(r.p_perm_D_holm)} & {pct(r.absD_excess)} & {pf(r.p_perm_absD_holm)} \\\\"
    + (r"\midrule" if (r.model == list(MODELS)[0] and r.cond == "T4") else "") for r in pdf.itertuples()])
for r in pdf.itertuples():
    k = f"rv{key(r.model)}{r.cond}"
    NUM[f"{k}Eperm"], NUM[f"{k}D"], NUM[f"{k}absx"] = r.p_perm_E_holm, r.D_signed, r.absD_excess
for m in MODELS:
    s = pdf[pdf.model == m]
    NUM[f"rvatt{key(m)}"] = float(s.attenuation_1_minus_2p.mean())
    NUM[f"rvmeanpo{key(m)}"] = float(s.mean_p_o.mean())

# ------------------------------------------------------------------------------------------ 1: stratification by p_o
print("strata ...", flush=True)
srows = []
for m in MODELS:
    for c in TR:
        cnt = cnt_cache[(m, c)]
        po = cnt.o1 / cnt.no
        E, D, AD, _, _ = stat_arrays(cnt.no.to_numpy(), cnt.o1.to_numpy(), cnt.nv.to_numpy(), cnt.v1.to_numpy())
        for name, mask in (("all runs approve ($\\hat p_o=0$)", po == 0), ("mixed ($0<\\hat p_o<1$)", (po > 0) & (po < 1)),
                           ("all runs block ($\\hat p_o=1$)", po == 1)):
            if mask.sum() == 0:
                continue
            e = E[mask.to_numpy()]
            d = D[mask.to_numpy()]
            lo, hi = an.cluster_bootstrap_ci(e, n_boot=4000, seed=42)[1:3]
            srows.append({"model": m, "cond": c, "stratum": name, "n_prs": int(mask.sum()), "E": float(e.mean()),
                          "E_lo": lo, "E_hi": hi, "D": float(d.mean())})
sdf = pd.DataFrame(srows)
sdf.to_csv(OUT / "strata_by_po.csv", index=False)
# Control for regression to the mean: strata are defined from the same original runs, so a no-op variant
# (identical prompt, independent runs) shows what a stratum looks like when nothing changed.
ctrl = []
for m in MODELS:
    pooled = []
    for c in TR:
        cn = counts(m, c, applied=False)
        flag = [noop.get((m, p, c), False) for p in cn.pr]
        pooled.append(cn[np.array(flag)])
    cn = pd.concat(pooled)
    po = cn.o1 / cn.no
    E, D, _, _, _ = stat_arrays(cn.no.to_numpy(), cn.o1.to_numpy(), cn.nv.to_numpy(), cn.v1.to_numpy())
    for name, mask in (("approve", po == 0), ("mixed", (po > 0) & (po < 1)), ("block", po == 1)):
        if mask.sum():
            ctrl.append({"model": m, "stratum": name, "n": int(mask.sum()), "E_noop": float(E[mask.to_numpy()].mean()),
                         "D_noop": float(D[mask.to_numpy()].mean())})
ctrl = pd.DataFrame(ctrl)
ctrl.to_csv(OUT / "strata_noop_control.csv", index=False)
comp = []
for m in MODELS:
    for c in TR:
        for name, tag in (("approve", "all runs approve"), ("mixed", "mixed"), ("block", "all runs block")):
            a_ = sdf[(sdf.model == m) & (sdf.cond == c) & (sdf.stratum.str.startswith(tag))]
            c_ = ctrl[(ctrl.model == m) & (ctrl.stratum == name)]
            if len(a_) and len(c_):
                comp.append({"model": m, "cond": c, "stratum": name, "n": int(a_.iloc[0].n_prs), "E_applied": a_.iloc[0].E,
                             "D_applied": a_.iloc[0].D, "n_noop": int(c_.iloc[0].n), "E_noop": c_.iloc[0].E_noop,
                             "D_noop": c_.iloc[0].D_noop})
comp = pd.DataFrame(comp)
comp["E_net"] = comp.E_applied - comp.E_noop
comp["D_net"] = comp.D_applied - comp.D_noop
comp.to_csv(OUT / "strata_net_of_regression.csv", index=False)
write_tex("rv_strata", [
    f"{SHORT[r.model] if (r.stratum == 'approve') else ''} & {r.stratum} & {r.n} / {r.n_noop} & {pct(r.E_applied)} & {pct(r.E_noop)} & {pct(r.E_net)} & {pct(r.D_applied)} & {pct(r.D_noop)} & {pct(r.D_net)} \\\\"
    + (r"\midrule" if (r.stratum == 'block' and r.model == list(MODELS)[0]) else "")
    for r in comp[comp.cond == "T1p"].itertuples()])

for m in MODELS:
    cnt = cnt_cache[(m, "T1p")]
    po = cnt.o1 / cnt.no
    NUM[f"rvmixed{key(m)}"] = float(((po > 0) & (po < 1)).mean())

# ------------------------------------------------------------------------------------------ 1: power simulation
print("power simulation ...", flush=True)
prow = []
for po in (0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
    for delta in (0.10, 0.20):
        pv = min(0.999, po + delta)
        theory = (pv - po) * (1 - 2 * po)
        hits_e, hits_d = 0, 0
        reps = 1500
        for _ in range(reps):
            o1 = RNG.binomial(5, po, 146)
            v1 = RNG.binomial(5, pv, 146)
            E, D, _, _, _ = stat_arrays(np.full(146, 5), o1, np.full(146, 5), v1)
            for arr, nm in ((E, "e"), (D, "d")):
                sd = arr.std(ddof=1)
                if sd == 0:
                    z = np.inf if arr.mean() != 0 else 0
                else:
                    z = arr.mean() / (sd / np.sqrt(146))
                if abs(z) > 1.96:
                    if nm == "e":
                        hits_e += 1
                    else:
                        hits_d += 1
        prow.append({"p_o": po, "shift": delta, "E_theory_pp": 100 * theory, "power_E": hits_e / reps, "power_D": hits_d / reps})
pw = pd.DataFrame(prow)
pw.to_csv(OUT / "power_vs_po.csv", index=False)
wide = pw.pivot(index="p_o", columns="shift", values=["E_theory_pp", "power_E", "power_D"])
write_tex("rv_power", [
    f"{po:.2f} & {m12.pct(wide.loc[po, ('E_theory_pp', 0.1)] / 100)} & {100 * wide.loc[po, ('power_E', 0.1)]:.0f} & {100 * wide.loc[po, ('power_D', 0.1)]:.0f} & "
    f"{m12.pct(wide.loc[po, ('E_theory_pp', 0.2)] / 100)} & {100 * wide.loc[po, ('power_E', 0.2)]:.0f} & {100 * wide.loc[po, ('power_D', 0.2)]:.0f} \\\\"
    for po in wide.index])

# ------------------------------------------------------------------------------------------ 3: multi-section diffs
print("multi-section ...", flush=True)
multi = {}
for p, pr in sel.items():
    _, files = mk.parse_diff(pr["diff"])
    paths = [f["path"] for f in files]
    multi[p] = len(paths) != len(set(paths))
NUM["rvnmulti"] = int(sum(multi.values()))
mrows = []
for m in MODELS:
    for c in TR:
        cnt = cnt_cache[(m, c)]
        E, D, _, B, X = stat_arrays(cnt.no.to_numpy(), cnt.o1.to_numpy(), cnt.nv.to_numpy(), cnt.v1.to_numpy())
        flag = cnt.pr.map(multi).to_numpy()
        for nm, mask in (("single-section PRs", ~flag), ("multi-section PRs", flag)):
            if mask.sum() < 2:
                continue
            lo, hi = an.cluster_bootstrap_ci(E[mask], n_boot=4000, seed=42)[1:3]
            mrows.append({"model": m, "cond": c, "group": nm, "n_prs": int(mask.sum()), "E": float(E[mask].mean()), "lo": lo, "hi": hi})
mdf = pd.DataFrame(mrows)
mdf.to_csv(OUT / "multi_section_strata.csv", index=False)
write_tex("rv_multi", [
    f"{SHORT[r.model] if (r.cond == 'T1p' and r.group.startswith('single')) else ''} & {LABEL[r.cond] if r.group.startswith('single') else ''} & {r.group} & {r.n_prs} & "
    f"{pct(r.E)} [{pct(r.lo)}, {pct(r.hi)}] \\\\" for r in mdf.itertuples()])
fp_multi = {}
for m in MODELS:
    s = d07[(d07.model == m) & (d07.condition == "orig") & (d07.y >= 0)]
    g = s.groupby("pr_id").y.mean()
    fp_multi[m] = (float(g[[multi[p] for p in g.index]].mean()), float(g[[not multi[p] for p in g.index]].mean()))
    NUM[f"rvfpmulti{key(m)}"], NUM[f"rvfpsingle{key(m)}"] = fp_multi[m]

# ------------------------------------------------------------------------------------------ 4: context truncation
print("context ...", flush=True)
allr = df[(df.has_run)].copy()
allr["tot"] = allr.ptok.fillna(0) + allr.etok.fillna(0)
ctx = []
for m in MODELS:
    s = allr[allr.model == m]
    npred = 4096 if "gpt-oss" in m else 2048
    ctx.append({"model": m, "n_runs": len(s), "max_ptok": int(s.ptok.max()), "p99_ptok": float(s.ptok.quantile(0.99)),
                "max_total": int(s.tot.max()), "n_total_gt_8192": int((s.tot > 8192).sum()),
                "n_ptok_gt_ctx_minus_npred": int((s.ptok > 8192 - npred).sum()),
                "prs_with_risk": int(s[s.ptok > 8192 - npred].pr_id.nunique()),
                "n_ptok_ge_8000": int((s.ptok >= 8000).sum())})
cdf = pd.DataFrame(ctx)
cdf.to_csv(OUT / "context_budget.csv", index=False)
for r in cdf.itertuples():
    NUM[f"rvmaxp{key(r.model)}"], NUM[f"rvmaxtot{key(r.model)}"] = r.max_ptok, r.max_total
    NUM[f"rvgt{key(r.model)}"], NUM[f"rvrisk{key(r.model)}"], NUM[f"rvriskprs{key(r.model)}"] = r.n_total_gt_8192, r.n_ptok_gt_ctx_minus_npred, r.prs_with_risk
# diff tokens vs prompt tokens: truncated prompts would show a ptok far below the diff size
sel_tok = {p: meta[p]["orig_tokens"] for p in prs}
ratio = d07[(d07.condition == "orig") & d07.ptok.notna()].copy()
ratio["dtok"] = ratio.pr_id.map(sel_tok)
ratio["r"] = ratio.ptok / ratio.dtok
NUM["rvratiomin"], NUM["rvratiomed"] = float(ratio.r.min()), float(ratio.r.median())
# sensitivity: drop PRs whose any run (any condition, either model) has a prompt above the safe length for gpt-oss
safe = {m: 8192 - (4096 if "gpt-oss" in m else 2048) for m in MODELS}
risky = {m: set(allr[(allr.model == m) & (allr.ptok > safe[m])].pr_id) for m in MODELS}
trows = []
for m in MODELS:
    ok = set(prs) - risky[m]
    for c in TR:
        cnt = counts(m, c, restrict=ok)
        E = stat_arrays(cnt.no.to_numpy(), cnt.o1.to_numpy(), cnt.nv.to_numpy(), cnt.v1.to_numpy())[0]
        lo, hi = an.cluster_bootstrap_ci(E, n_boot=4000, seed=42)[1:3]
        trows.append({"model": m, "cond": c, "n_prs": len(cnt), "E": float(E.mean()), "lo": lo, "hi": hi, "n_dropped": len(risky[m])})
tdf = pd.DataFrame(trows)
tdf.to_csv(OUT / "no_context_risk_sensitivity.csv", index=False)
write_tex("rv_ctx", [
    f"{SHORT[r.model] if r.cond == 'T1p' else ''} & {LABEL[r.cond]} & {r.n_dropped} & {r.n_prs} & {pct(r.E)} [{pct(r.lo)}, {pct(r.hi)}] \\\\"
    for r in tdf.itertuples()])

# ------------------------------------------------------------------------------------------ 9: missingness by condition
print("missingness ...", flush=True)
mi = d07[d07.condition.isin(("orig",) + TR)].copy()
mi["invalid"] = (~mi.parse_ok).astype(int)
mi["length"] = (mi.done == "length").astype(int)
mrow = []
for m in MODELS:
    for c in ("orig",) + TR:
        s = mi[(mi.model == m) & (mi.condition == c)]
        mrow.append({"model": m, "cond": c, "runs": len(s), "invalid": int(s.invalid.sum()), "invalid_rate": s.invalid.mean(),
                     "length": int(s.length.sum())})
    sub = mi[mi.model == m]
    X = pd.get_dummies(sub.condition, dtype=float).drop(columns=["orig"])
    X = sm.add_constant(X)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fit = sm.GEE(sub.invalid.astype(float), X, groups=sub.pr_id.astype(str), family=families.Binomial(),
                     cov_struct=cov_struct.Exchangeable()).fit(maxiter=200)
    for c in TR:
        mrow.append({"model": m, "cond": c + "_vs_orig_OR", "runs": np.nan, "invalid": math.exp(fit.params[c]),
                     "invalid_rate": fit.pvalues[c], "length": np.nan})
mtab = pd.DataFrame(mrow)
mtab.to_csv(OUT / "missingness_by_condition.csv", index=False)
mrows_tex = []
for m in MODELS:
    for c in ("orig",) + TR:
        r = mtab[(mtab.model == m) & (mtab.cond == c)].iloc[0]
        orr = ""
        if c != "orig" and "gpt-oss" in m:
            o = mtab[(mtab.model == m) & (mtab.cond == c + "_vs_orig_OR")].iloc[0]
            orr = f"{o.invalid:.2f} ($p$={pf(o.invalid_rate)})"
        mrows_tex.append(f"{SHORT[m] if c == 'orig' else ''} & {LABEL.get(c, c)} & {int(r.runs)} & {int(r.invalid)} ({pct(r.invalid_rate)}\\%) & {int(r.length)} & {orr} \\\\")
write_tex("rv_missing", mrows_tex)
# fail as a third outcome (category 2): flip = any difference of categories, same pair structure
f3 = []
y3 = d07.assign(y3=np.where(d07.y >= 0, d07.y, 2)).pivot_table(index=["model", "pr_id", "condition"], columns="seed", values="y3",
                                                              aggfunc="first")
for m in MODELS:
    for c in TR:
        rows = []
        for p in prs:
            if noop.get((m, p, c), False) or (m, p, "orig") not in y3.index or (m, p, c) not in y3.index:
                continue
            o = y3.loc[(m, p, "orig")].reindex(SEEDS).to_numpy(float)
            v = y3.loc[(m, p, c)].reindex(SEEDS).to_numpy(float)
            if np.isnan(o).any() or np.isnan(v).any():
                continue
            b = np.mean([o[i] != o[j] for i in range(5) for j in range(i + 1, 5)])
            x = np.mean([o[i] != v[j] for i in range(5) for j in range(5)])
            rows.append(x - b)
        mean, lo, hi, _ = an.cluster_bootstrap_ci(np.array(rows), n_boot=4000, seed=42)
        f3.append({"model": m, "cond": c, "n_prs": len(rows), "E3": mean, "lo": lo, "hi": hi})
f3 = pd.DataFrame(f3)
f3.to_csv(OUT / "fail_as_third_outcome.csv", index=False)
write_tex("rv_fail3", [f"{SHORT[r.model] if r.cond == 'T1p' else ''} & {LABEL[r.cond]} & {r.n_prs} & {pct(r.E3)} [{pct(r.lo)}, {pct(r.hi)}] \\\\"
                       for r in f3.itertuples()])

# ------------------------------------------------------------------------------------------ 10: timeline of the full run
print("timeline ...", flush=True)
tl = []
full = df[df.has_run].copy()
full["ts"] = [runs[j]["ts_utc"] for j in full.job_id]
full["grp"] = np.where(full.condition == "T1p", "T1$'$ batch", "main batch")
fmain = full[full.pr_id.isin(sel.keys()) & full.condition.isin(("orig", "T1", "T2", "T3", "T4", "N", "T1p")) & ~full.posctrl]
for (m, g), s in fmain.groupby(["model", "grp"]):
    tl.append({"model": m, "batch": g, "first_run_utc": s.ts.min()[:16], "last_run_utc": s.ts.max()[:16], "runs": len(s)})
tl = pd.DataFrame(tl)
tl.to_csv(OUT / "run_timeline.csv", index=False)
write_tex("rv_timeline", [f"{SHORT[r.model]} & {r.batch} & {r.first_run_utc.replace('T', ' ')} & {r.last_run_utc.replace('T', ' ')} & {r.runs} \\\\"
                          for r in tl.itertuples()])
for r in tl.itertuples():
    NUM[f"rvstart{key(r.model)}{'T1p' if 'T1' in r.batch else 'main'}"] = r.first_run_utc[:10]

# ------------------------------------------------------------------------------------------ 6: aliasing in T1'
print("aliasing ...", flush=True)
alias = {"n_changed": 0, "reuse_across_functions": 0, "reuse_within_function": 0, "self_cls_renamed": 0, "median_names": [], "examples": []}
for p in prs:
    v = meta[p]["variants"].get("T1p")
    if not v or v["no_op"]:
        continue
    alias["n_changed"] += 1
    new2old = {}
    n_names = 0
    for path, plan in v["renames"].items():
        for fn, mp in plan.items():
            seen_in_fn = {}
            for o, n in mp.items():
                n_names += 1
                new2old.setdefault(n, set()).add((path, fn, o))
                if o in ("self", "cls"):
                    alias["self_cls_renamed"] += 1
                    alias["examples"].append((p, fn, o))
                if n in seen_in_fn:
                    alias["reuse_within_function"] += 1
                seen_in_fn[n] = o
    if any(len({(a, b) for a, b, _ in s}) > 1 for s in new2old.values()):
        alias["reuse_across_functions"] += 1
    alias["median_names"].append(n_names)
NUM["rvalchanged"] = alias["n_changed"]
NUM["rvalacross"] = alias["reuse_across_functions"]
NUM["rvalwithin"] = alias["reuse_within_function"]
NUM["rvalself"] = alias["self_cls_renamed"]
NUM["rvalmedian"] = float(np.median(alias["median_names"]))
json.dump({k: v for k, v in alias.items() if k != "median_names"}, open(OUT / "t1p_aliasing.json", "w"), indent=1)

# ------------------------------------------------------------------------------------------ 11: covariates and H3 on E
print("H1 with pre-treatment covariate; H3 on E ...", flush=True)
orig_ptok = d07[(d07.condition == "orig") & d07.ptok.notna()].groupby(["model", "pr_id"]).ptok.mean().to_dict()
h1r = []
for m in MODELS:
    for c in TR:
        sub = d07[(d07.model == m) & (d07.condition.isin(["orig", c])) & (d07.y >= 0)].copy()
        applied_prs = set(d07[(d07.model == m) & (d07.condition == c) & (~d07.noop)].pr_id)
        sub = sub[sub.pr_id.isin(applied_prs)]
        sub["opt"] = [orig_ptok.get((m, p), np.nan) for p in sub.pr_id]
        sub = sub.dropna(subset=["opt"])
        sub["z"] = (np.log(sub.opt) - np.log(sub.opt).mean()) / np.log(sub.opt).std()
        sub["is_var"] = (sub.condition == c).astype(float)
        X = sm.add_constant(sub[["is_var", "z"]], has_constant="add")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = sm.GEE(sub.y.astype(float), X, groups=sub.pr_id.astype(str), family=families.Binomial(),
                         cov_struct=cov_struct.Exchangeable()).fit(maxiter=200)
        h1r.append({"model": m, "cond": c, "OR": math.exp(fit.params["is_var"]), "p": float(fit.pvalues["is_var"])})
h1r = pd.DataFrame(h1r)
h1r["p_holm"] = an.holm_bonferroni(h1r.p.tolist())
h1r.to_csv(OUT / "h1_orig_length_covariate.csv", index=False)
write_tex("rv_h1orig", [f"{SHORT[r.model] if r.cond == 'T1p' else ''} & {LABEL[r.cond]} & {r.OR:.2f} & {pf(r.p)} & {pf(r.p_holm)} \\\\"
                        for r in h1r.itertuples()])
for r in h1r.itertuples():
    NUM[f"rvh1o{key(r.model)}{r.cond}"] = r.OR

dose = {}
for p in prs:
    o = (ROOT / "data/variants" / p / "orig.diff").read_text(encoding="utf-8").split()
    for c in TR:
        if not meta[p]["variants"].get(c, {"no_op": True})["no_op"]:
            dose[(p, c)] = m12.lev(o, (ROOT / "data/variants" / p / f"{c}.diff").read_text(encoding="utf-8").split())
h3rows = []
for m in MODELS:
    rows = []
    for c in TR:
        cnt = cnt_cache[(m, c)]
        E, D, AD, B, X = stat_arrays(cnt.no.to_numpy(), cnt.o1.to_numpy(), cnt.nv.to_numpy(), cnt.v1.to_numpy())
        for p, e, d_, b_, ad in zip(cnt.pr, E, D, B, AD):
            if (p, c) in dose:
                rows.append({"pr": p, "cond": c, "E": e, "absD": ad, "B": b_, "ld": math.log1p(dose[(p, c)]),
                             "lines": math.log(sel[p]["n_lines"])})
    dd = pd.DataFrame(rows)
    for outcome in ("E", "absD"):
        for spec, cols in (("log dose", ["ld"]), ("log dose + $B_p$ + log size", ["ld", "B", "lines"])):
            X = pd.concat([dd[cols], pd.get_dummies(dd.cond, drop_first=True, dtype=float)], axis=1)
            X = sm.add_constant(X, has_constant="add")
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                fit = sm.GEE(dd[outcome], X, groups=dd.pr, family=families.Gaussian(), cov_struct=cov_struct.Exchangeable()).fit(maxiter=200)
            h3rows.append({"model": m, "outcome": outcome, "spec": spec, "beta": float(fit.params["ld"]), "se": float(fit.bse["ld"]),
                           "p": float(fit.pvalues["ld"]), "n": len(dd)})
h3 = pd.DataFrame(h3rows)
h3.to_csv(OUT / "h3_on_E.csv", index=False)
def sg(x):
    return f"{100 * x:+.2f}".replace("-", "$-$")


write_tex("rv_h3e", [f"{SHORT[r.model]} & " + ("$E_p$" if r.outcome == "E" else "$|D_p|$") + f" & {r.spec} & {r.n} & {sg(r.beta)} ({100 * r.se:.2f}) & {pf(r.p)} \\\\"
                     for r in h3.itertuples()])
for r in h3.itertuples():
    NUM[f"rvh3{key(r.model)}{r.outcome}{'adj' if 'B_p' in r.spec else 'raw'}"] = r.p

# ------------------------------------------------------------------------------------------ 12: subsets
print("subsets ...", flush=True)
srows = []
for m in MODELS:
    a = counts(m, "T1p").set_index("pr")
    b = counts(m, "T1").set_index("pr")
    common = a.index.intersection(b.index)
    Ea = stat_arrays(a.loc[common].no.to_numpy(), a.loc[common].o1.to_numpy(), a.loc[common].nv.to_numpy(), a.loc[common].v1.to_numpy())[0]
    Eb = stat_arrays(b.loc[common].no.to_numpy(), b.loc[common].o1.to_numpy(), b.loc[common].nv.to_numpy(), b.loc[common].v1.to_numpy())[0]
    for name, arr in (("T1 (defective)", Eb), ("T1$'$ (verified)", Ea), ("difference T1 $-$ T1$'$", Eb - Ea)):
        mean, lo, hi, _ = an.cluster_bootstrap_ci(arr, n_boot=10000, seed=42)
        srows.append({"model": m, "measure": name, "n_common": len(common), "E": mean, "lo": lo, "hi": hi})
sub = pd.DataFrame(srows)
sub.to_csv(OUT / "t1_vs_t1p_common_prs.csv", index=False)
write_tex("rv_common", [f"{SHORT[r.model] if r.measure.startswith('T1 (') else ''} & {r.measure} & {r.n_common} & {pct(r.E)} [{pct(r.lo)}, {pct(r.hi)}] \\\\"
                        for r in sub.itertuples()])
for r in sub.itertuples():
    if r.measure.startswith("difference"):
        NUM[f"rvcommon{key(r.model)}"], NUM[f"rvcommonn{key(r.model)}"] = r.E, r.n_common
# RQ5: paired comparison on PRs where T1', T3 and T4 were all applied
prow = []
for m in MODELS:
    cs = {c: counts(m, c).set_index("pr") for c in ("T1p", "T3", "T4")}
    common = cs["T1p"].index.intersection(cs["T3"].index).intersection(cs["T4"].index)
    Es = {c: stat_arrays(cs[c].loc[common].no.to_numpy(), cs[c].loc[common].o1.to_numpy(), cs[c].loc[common].nv.to_numpy(),
                         cs[c].loc[common].v1.to_numpy())[0] for c in cs}
    for a, b in (("T1p", "T4"), ("T3", "T4"), ("T1p", "T3")):
        mean, lo, hi, p = an.cluster_bootstrap_ci(Es[a] - Es[b], n_boot=10000, seed=42)
        prow.append({"model": m, "contrast": f"{LABEL[a]} $-$ {LABEL[b]}", "n_common": len(common), "diff": mean, "lo": lo, "hi": hi})
rq5 = pd.DataFrame(prow)
rq5.to_csv(OUT / "rq5_paired.csv", index=False)
write_tex("rv_rq5", [f"{SHORT[r.model] if r.contrast.startswith(LABEL['T1p']) and 'T4' in r.contrast else ''} & {r.contrast} & {r.n_common} & {pct(r.diff)} [{pct(r.lo)}, {pct(r.hi)}] \\\\"
                     for r in rq5.itertuples()])

# ------------------------------------------------------------------------------------------ 13: controls, P2
print("controls ...", flush=True)
ctr = []
cnt_n = {}
for p in prs:
    d = meta[p]["variants"]["N"]["mutation_description"] if meta[p]["variants"]["N"]["n_sites"] else "none"
    ctx = d.startswith("Context line")
    cnt_n[p] = ("context line" if ctx else ("string/import" if d.startswith("Mutated") else ("integer literal" if "integer literal" in d else ("operator/boolean" if d != "none" else "none"))))
ncat = pd.Series(cnt_n).value_counts()
ncat.to_csv(OUT / "fault_injection_types.csv")
for k, v in ncat.items():
    NUM[f"rvfault{k.split('/')[0].split()[0]}"] = int(v)
p2rows = []
d0 = df[(df.temperature == 0.0) & (~df.posctrl)]
for m in MODELS:
    for pv in ("p1", "p2_sensitivity"):
        s = d0[(d0.model == m) & (d0.pv == pv)]
        p2p = set(d0[(d0.model == m) & (d0.pv == "p2_sensitivity")].pr_id)
        flips = []
        for p in p2p:
            o = s[(s.pr_id == p) & (s.condition == "orig") & (s.rep == 0) & (s.y >= 0)].y
            v = s[(s.pr_id == p) & (s.condition == "T1p") & (s.y >= 0)].y
            if len(o) and len(v) and not noop.get((m, p, "T1p"), False):
                flips.append(float(o.iloc[0] != v.iloc[0]))
        p2rows.append({"model": m, "prompt": pv, "n_applied_prs": len(flips), "flip_rate_orig_vs_T1p": float(np.mean(flips)) if flips else float("nan")})
p2 = pd.DataFrame(p2rows)
p2.to_csv(OUT / "p2_flip_T1p.csv", index=False)
write_tex("rv_p2", [f"{SHORT[r.model]} & {'P1' if r.prompt == 'p1' else 'P2'} & {r.n_applied_prs} & {pct(r.flip_rate_orig_vs_T1p)} \\\\" for r in p2.itertuples()])

# ------------------------------------------------------------------------------------------ 14: era (Python 2 / old PRs)
print("era ...", flush=True)
yr = pd.Series({p: int(created[p]) for p in prs})
NUM["rvyrmed"] = float(yr.median())
NUM["rvnold"] = int((yr <= 2015).sum())
erows = []
for m in MODELS:
    s = d07[(d07.model == m) & (d07.condition == "orig") & (d07.y >= 0)].groupby("pr_id").y.mean()
    old = [p for p in s.index if yr[p] <= 2015]
    new = [p for p in s.index if yr[p] > 2015]
    erows.append({"model": m, "era": "created <= 2015", "n_prs": len(old), "FP_orig": float(s[old].mean())})
    erows.append({"model": m, "era": "created >= 2016", "n_prs": len(new), "FP_orig": float(s[new].mean())})
    for c in TR:
        cnt = cnt_cache[(m, c)]
        E = stat_arrays(cnt.no.to_numpy(), cnt.o1.to_numpy(), cnt.nv.to_numpy(), cnt.v1.to_numpy())[0]
        flag = cnt.pr.map(lambda p: yr[p] <= 2015).to_numpy()
        for nm, mask in (("created <= 2015", flag), ("created >= 2016", ~flag)):
            if mask.sum() >= 3:
                erows.append({"model": m, "era": nm, "cond": c, "n_prs": int(mask.sum()), "E": float(E[mask].mean())})
edf = pd.DataFrame(erows)
edf.to_csv(OUT / "era_strata.csv", index=False)
fp = edf[edf.cond.isna()] if "cond" in edf else edf
write_tex("rv_era", [f"{SHORT[r.model]} & {r.era.replace('<=', '$\\le$').replace('>=', '$\\ge$')} & {r.n_prs} & {pct(r.FP_orig)} \\\\" for r in fp.itertuples()])
for r in fp.itertuples():
    NUM[f"rvera{key(r.model)}{'old' if '<=' in r.era else 'new'}"] = r.FP_orig
    NUM[f"rvera{key(r.model)}{'old' if '<=' in r.era else 'new'}n"] = r.n_prs
eT = edf[edf.cond == "T1p"]
for r in eT.itertuples():
    NUM[f"rvEera{key(r.model)}{'old' if '<=' in r.era else 'new'}"] = r.E

# T2 PRs created before 2016
t2prs = [p for p in prs if not meta[p]["variants"]["T2"]["no_op"]]
NUM["rvt2old"] = int(sum(yr[p] <= 2015 for p in t2prs))
NUM["rvt2n"] = len(t2prs)

# ------------------------------------------------------------------------------------------ 11/others: test vs source files
print("test files ...", flush=True)
tf = {}
for p, pr in sel.items():
    _, files = mk.parse_diff(pr["diff"])
    paths = [f["path"] for f in files if f["path"].endswith(".py")]
    tf[p] = "test" if paths and all(("test" in x.lower()) for x in paths) else ("source" if paths and not any("test" in x.lower() for x in paths) else "mixed")
trow = []
for m in MODELS:
    for c in TR:
        cnt = cnt_cache[(m, c)]
        E = stat_arrays(cnt.no.to_numpy(), cnt.o1.to_numpy(), cnt.nv.to_numpy(), cnt.v1.to_numpy())[0]
        kind = cnt.pr.map(tf).to_numpy()
        for g in ("source", "test", "mixed"):
            mask = kind == g
            if mask.sum() >= 5:
                lo, hi = an.cluster_bootstrap_ci(E[mask], n_boot=4000, seed=42)[1:3]
                trow.append({"model": m, "cond": c, "files": g, "n_prs": int(mask.sum()), "E": float(E[mask].mean()), "lo": lo, "hi": hi})
tdf2 = pd.DataFrame(trow)
tdf2.to_csv(OUT / "test_vs_source.csv", index=False)
write_tex("rv_testsrc", [f"{SHORT[r.model] if (r.cond == 'T1p' and r.files == 'source') else ''} & {LABEL[r.cond] if r.files == 'source' else ''} & "
                         f"{r.files} & {r.n_prs} & {pct(r.E)} [{pct(r.lo)}, {pct(r.hi)}] \\\\" for r in tdf2.itertuples()])
NUM["rvntest"] = int(sum(v == "test" for v in tf.values()))
NUM["rvnsrc"] = int(sum(v == "source" for v in tf.values()))
NUM["rvnmixed"] = int(sum(v == "mixed" for v in tf.values()))

# ------------------------------------------------------------------------------------------ macros
spell = {"0": "Zero", "1": "One", "2": "Two", "3": "Three", "4": "Four", "5": "Five", "6": "Six", "7": "Seven", "8": "Eight", "9": "Nine",
         "_": "", "'": "p", "-": "", " ": ""}


def fmt(k, v):
    if isinstance(v, str):
        return v
    if isinstance(v, (int, np.integer)):
        return f"{int(v):,}".replace(",", "\\,") if abs(v) >= 10000 else str(int(v))
    v = float(v)
    if k.startswith(("rvatt", "rvh1o", "rvratio")):
        return f"{v:.2f}"
    if "Eperm" in k or k.startswith("rvh3"):
        return pf(v)
    if k.startswith(("rvmeanpo", "rvmixed", "rvfp", "rvera", "rvEera", "rvcommon", "rvD", "rvabsx", "rvqwen", "rvgptoss")) or "absx" in k or k.endswith("D"):
        return pct(v)
    return f"{v:.4g}"


lines = []
for k, v in NUM.items():
    name = "".join(spell.get(ch, ch) for ch in k)
    lines.append("\\newcommand{\\" + name + "}{" + fmt(k, v) + "}")
(ROOT / "paper" / "numbers_review.tex").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
json.dump({k: (float(v) if isinstance(v, (float, np.floating)) else (int(v) if isinstance(v, (int, np.integer)) else v)) for k, v in NUM.items()},
          open(OUT / "numbers_review.json", "w", encoding="utf-8"), indent=1)
print("done.", flush=True)
