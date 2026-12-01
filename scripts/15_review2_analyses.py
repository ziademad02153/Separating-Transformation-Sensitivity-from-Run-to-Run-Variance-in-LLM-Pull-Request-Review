"""
15_review2_analyses.py — Supplementary post hoc robustness and concentration analyses (DEV-012, addendum): per-cell concentration of the effect,
cross-fitted strata, aliasing strata, missingness by repository and diff length, T2 without Python-2-era PRs,
fault-control sensitivity, context-limit runs, and preparation (not coding) of a redesigned content-audit sheet.
Outputs: results/review/*.csv, results/audit_v2/*, paper/tables/rv2_*.tex, paper/numbers_review2.tex.
"""
from __future__ import annotations

import importlib
import itertools
import json
import re
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.genmod.cov_struct as cov_struct
import statsmodels.genmod.families as families

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
m12 = importlib.import_module("scripts.12_paper_analysis")
an = m12.an
OUT = ROOT / "results" / "review"
AUD = ROOT / "results" / "audit_v2"
AUD.mkdir(parents=True, exist_ok=True)
TEX = ROOT / "paper" / "tables"
MODELS, SHORT, TR, LABEL, SEEDS = m12.MODELS, m12.SHORT, m12.TR, m12.LABEL, m12.SEEDS
RNG = np.random.default_rng(20261202)
NUM: dict = {}


def pct(x, d=1):
    return m12.pct(x, d)


def write_tex(name, rows):
    m12.TEX = TEX
    m12.write_tex(name, "\n".join(rows))


def key(m):
    return SHORT[m].replace("-", "").replace("3", "").lower()


print("loading ...", flush=True)
jobs, runs = m12.load()
df = m12.build_df(jobs, runs)
d07 = df[(df.pv == "p1") & (~df.posctrl) & (df.temperature == 0.7)].copy()
piv = d07.assign(yy=d07.y.where(d07.y >= 0)).pivot_table(index=["model", "pr_id", "condition"], columns="seed", values="yy", aggfunc="first")
noop = d07[d07.condition.isin(TR)].groupby(["model", "pr_id", "condition"])["noop"].any().to_dict()
prs = sorted(d07.pr_id.unique())
meta = {p: json.loads((ROOT / "data/variants" / p / "meta.json").read_text(encoding="utf-8")) for p in prs}
sel = {json.loads(l)["instance_id"]: json.loads(l) for l in open(ROOT / "data/manifest/selected_prs.jsonl", encoding="utf-8")}
created = {}
for l in open(ROOT / "SWRench/data/swr_datasets_d5c5.jsonl", encoding="utf-8"):
    d = json.loads(l)
    created[d["instance_id"]] = int(d["created_at"][:4])


def arr(m, p, c):
    if (m, p, c) not in piv.index:
        return None
    return piv.loc[(m, p, c)].reindex(SEEDS).to_numpy(float)


def pr_E(m, p, c):
    o, v = arr(m, p, "orig"), arr(m, p, c)
    if o is None or v is None:
        return None
    o, v = o[~np.isnan(o)], v[~np.isnan(v)]
    if len(o) < 2 or len(v) < 1:
        return None
    b = np.mean([o[i] != o[j] for i in range(len(o)) for j in range(i + 1, len(o))])
    x = np.mean([a != bb for a in o for bb in v])
    return x - b


# --------------------------------------------------------------------------- 1. concentration of the effect
rows = []
for m in MODELS:
    for c in TR:
        E = np.array([e for p in prs if not noop.get((m, p, c), False) and (e := pr_E(m, p, c)) is not None])
        pos = np.sort(E[E > 0])[::-1]
        k50 = int(np.searchsorted(np.cumsum(pos), 0.5 * pos.sum()) + 1) if len(pos) else 0
        top5 = float(pos[:5].sum() / pos.sum()) if len(pos) else float("nan")
        rows.append({"model": m, "cond": c, "n": len(E), "n_pos": int((E > 1e-12).sum()), "n_zero": int((np.abs(E) <= 1e-12).sum()),
                     "n_neg": int((E < -1e-12).sum()), "k_for_half_of_positive_sum": k50, "top5_share_of_positive_E": top5})
conc = pd.DataFrame(rows)
conc.to_csv(OUT / "effect_concentration.csv", index=False)
write_tex("rv2_conc", [f"{SHORT[r.model] if r.cond == 'T1p' else ''} & {LABEL[r.cond]} & {r.n} & {r.n_pos} / {r.n_zero} / {r.n_neg} & {r.k_for_half_of_positive_sum} & {pct(r.top5_share_of_positive_E, 0)}\\% \\\\"
                       for r in conc.itertuples()])

# --------------------------------------------------------------------------- 2. cross-fitted strata
print("cross-fitting ...", flush=True)
splits = list(itertools.combinations(range(5), 2))


def crossfit_table(m, entries, nboot=2000):
    """entries: list of (pr, cond). Returns per-stratum E and D (mean over the 10 splits) with bootstrap CI arrays."""
    Es, Ds, St = [], [], []
    for p, c in entries:
        o, v = arr(m, p, "orig"), arr(m, p, c)
        if o is None or v is None:
            continue
        ev, dv, sv = [], [], []
        for a, b in splits:
            rest = [i for i in range(5) if i not in (a, b)]
            ro = o[rest]
            ro = ro[~np.isnan(ro)]
            sel_o = o[[a, b]]
            sel_o = sel_o[~np.isnan(sel_o)]
            vv = v[~np.isnan(v)]
            if len(ro) < 2 or len(sel_o) < 2 or len(vv) < 1:
                ev.append(np.nan); dv.append(np.nan); sv.append(-1)
                continue
            bb = np.mean([ro[i] != ro[j] for i in range(len(ro)) for j in range(i + 1, len(ro))])
            xx = np.mean([x != y for x in ro for y in vv])
            ev.append(xx - bb)
            dv.append(vv.mean() - ro.mean())
            sv.append(0 if sel_o.sum() == 0 else (2 if sel_o.sum() == 2 else 1))
        Es.append(ev); Ds.append(dv); St.append(sv)
    return np.array(Es, float).T, np.array(Ds, float).T, np.array(St).T  # shape (split, pr)


def strat_stats(E, D, S, w=None):
    out = {}
    for lvl, name in ((0, "approve"), (1, "mixed"), (2, "block")):
        vals_e, vals_d = [], []
        for s in range(E.shape[0]):
            mask = (S[s] == lvl) & ~np.isnan(E[s])
            ww = np.ones(E.shape[1]) if w is None else w
            den = (ww * mask).sum()
            if den > 0:
                vals_e.append((ww * np.where(mask, E[s], 0)).sum() / den)
                vals_d.append((ww * np.where(mask, D[s], 0)).sum() / den)
        out[name] = (np.mean(vals_e) if vals_e else np.nan, np.mean(vals_d) if vals_d else np.nan)
    return out


cf_rows = []
for m in MODELS:
    ent_app = [(p, "T1p") for p in prs if not noop.get((m, p, "T1p"), False)]
    ent_ctl = [(p, c) for c in TR for p in prs if noop.get((m, p, c), False)]
    EA, DA, SA = crossfit_table(m, ent_app)
    EC, DC, SC = crossfit_table(m, ent_ctl)
    obs_a, obs_c = strat_stats(EA, DA, SA), strat_stats(EC, DC, SC)
    nA, nC = EA.shape[1], EC.shape[1]
    ba = {k: [] for k in obs_a}
    bc = {k: [] for k in obs_c}
    for _ in range(1500):
        wa = np.bincount(RNG.integers(0, nA, nA), minlength=nA).astype(float)
        wc = np.bincount(RNG.integers(0, nC, nC), minlength=nC).astype(float)
        sa, sc = strat_stats(EA, DA, SA, wa), strat_stats(EC, DC, SC, wc)
        for k in ba:
            ba[k].append(sa[k]); bc[k].append(sc[k])
    for k in obs_a:
        net_e = obs_a[k][0] - obs_c[k][0]
        net_d = obs_a[k][1] - obs_c[k][1]
        be = np.array([a[0] - c_[0] for a, c_ in zip(ba[k], bc[k])])
        bd = np.array([a[1] - c_[1] for a, c_ in zip(ba[k], bc[k])])
        n_app = round(float(np.mean([(SA[s] == {"approve": 0, "mixed": 1, "block": 2}[k]).sum() for s in range(SA.shape[0])])), 1)
        cf_rows.append({"model": m, "stratum": k, "n_applied_avg": n_app, "E_applied": obs_a[k][0], "E_control": obs_c[k][0], "E_net": net_e,
                        "E_net_lo": np.nanpercentile(be, 2.5), "E_net_hi": np.nanpercentile(be, 97.5), "D_net": net_d,
                        "D_net_lo": np.nanpercentile(bd, 2.5), "D_net_hi": np.nanpercentile(bd, 97.5)})
cf = pd.DataFrame(cf_rows)
cf.to_csv(OUT / "strata_crossfitted_T1p.csv", index=False)
write_tex("rv2_cross", [f"{SHORT[r.model] if r.stratum == 'approve' else ''} & {r.stratum} & {r.n_applied_avg} & {pct(r.E_applied)} & {pct(r.E_control)} & {pct(r.E_net)} [{pct(r.E_net_lo)}, {pct(r.E_net_hi)}] & {pct(r.D_net)} [{pct(r.D_net_lo)}, {pct(r.D_net_hi)}] \\\\"
                        for r in cf.itertuples()])

# --------------------------------------------------------------------------- 3. aliasing strata for T1'
print("aliasing strata ...", flush=True)
reuse = {}
for p in prs:
    v = meta[p]["variants"].get("T1p")
    if not v or v["no_op"]:
        continue
    new2fn = {}
    for path, plan in v["renames"].items():
        for fn, mp in plan.items():
            for o, n in mp.items():
                new2fn.setdefault(n, set()).add((path, fn))
    reuse[p] = any(len(s) > 1 for s in new2fn.values())
arows = []
for m in MODELS:
    ee = {True: [], False: []}
    dd = {True: [], False: []}
    for p, flag in reuse.items():
        e = pr_E(m, p, "T1p")
        o, v = arr(m, p, "orig"), arr(m, p, "T1p")
        if e is None or noop.get((m, p, "T1p"), False):
            continue
        ee[flag].append(e)
        dd[flag].append(np.nanmean(v) - np.nanmean(o))
    for flag in (True, False):
        mean, lo, hi, _ = an.cluster_bootstrap_ci(np.array(ee[flag]), n_boot=10000, seed=42)
        arows.append({"model": m, "group": "names reused across functions" if flag else "no reuse", "n_prs": len(ee[flag]), "E": mean, "lo": lo, "hi": hi,
                      "D": float(np.mean(dd[flag]))})
    a, b = np.array(ee[True]), np.array(ee[False])
    bs = [RNG.choice(a, len(a)).mean() - RNG.choice(b, len(b)).mean() for _ in range(10000)]
    arows.append({"model": m, "group": "difference (reuse - no reuse)", "n_prs": len(a) + len(b), "E": a.mean() - b.mean(),
                  "lo": float(np.percentile(bs, 2.5)), "hi": float(np.percentile(bs, 97.5)), "D": float(np.mean(dd[True]) - np.mean(dd[False]))})
adf = pd.DataFrame(arows)
adf.to_csv(OUT / "t1p_aliasing_strata.csv", index=False)
write_tex("rv2_alias", [f"{SHORT[r.model] if r.group.startswith('names') else ''} & {r.group} & {r.n_prs} & {pct(r.E)} [{pct(r.lo)}, {pct(r.hi)}] & {pct(r.D)} \\\\" for r in adf.itertuples()])

# --------------------------------------------------------------------------- 4. missingness by repository and diff length
print("missingness ...", flush=True)
mi = d07[d07.condition.isin(("orig",) + TR)].copy()
mi["invalid"] = (~mi.parse_ok).astype(int)
mi["dtok"] = mi.pr_id.map(lambda p: meta[p]["orig_tokens"])
mi["terc"] = pd.qcut(mi.dtok, 3, labels=["short", "medium", "long"])
mi["repo_g"] = mi.repo.where(mi.repo.isin(["sympy/sympy", "scikit-learn/scikit-learn", "matplotlib/matplotlib"]), "other repositories")
mrows = []
for m in MODELS:
    s = mi[mi.model == m]
    for g, name in ((s.terc, "diff length"), (s.repo_g, "repository")):
        for lvl, ss in s.groupby(g, observed=True):
            mrows.append({"model": m, "by": name, "level": str(lvl), "runs": len(ss), "invalid": int(ss.invalid.sum()), "rate": float(ss.invalid.mean())})
    X = pd.DataFrame({"const": 1.0, "z": (np.log(s.dtok) - np.log(s.dtok).mean()) / np.log(s.dtok).std()})
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            fit = sm.GEE(s.invalid.astype(float), X, groups=s.pr_id.astype(str), family=families.Binomial(), cov_struct=cov_struct.Exchangeable()).fit(maxiter=200)
            p_len, or_len = float(fit.pvalues["z"]), float(np.exp(fit.params["z"]))
        except Exception:
            p_len, or_len = float("nan"), float("nan")
    mrows.append({"model": m, "by": "GEE odds ratio per SD of log diff length", "level": "", "runs": len(s), "invalid": or_len, "rate": p_len})
mm = pd.DataFrame(mrows)
mm.to_csv(OUT / "missingness_by_repo_length.csv", index=False)
write_tex("rv2_miss", [f"{SHORT[r.model]} & {r.by} & {r.level} & {r.runs} & " + (f"{int(r.invalid)} ({pct(r.rate)}\\%)" if r.level else f"OR {r.invalid:.2f}, $p$={m12.pfmt(r.rate)}") + " \\\\"
                       for r in mm.itertuples()])
g = mm[(mm.model == "gpt-oss:20b") & (mm.by.str.startswith("GEE"))].iloc[0]
NUM["rv2gptlenOR"], NUM["rv2gptlenp"] = f"{g.invalid:.2f}", m12.pfmt(g.rate)
t = mm[(mm.model == "gpt-oss:20b") & (mm.by == "diff length")]
NUM["rv2gptshort"], NUM["rv2gptlong"] = pct(t[t.level == "short"].rate.iloc[0]), pct(t[t.level == "long"].rate.iloc[0])

# --------------------------------------------------------------------------- 5. T2 without Python-2-era PRs; N control without context faults
t2 = []
for m in MODELS:
    E_all = np.array([e for p in prs if not noop.get((m, p, "T2"), False) and (e := pr_E(m, p, "T2")) is not None])
    E_new = np.array([e for p in prs if not noop.get((m, p, "T2"), False) and created[p] > 2015 and (e := pr_E(m, p, "T2")) is not None])
    for name, E in (("all applied T2 PRs", E_all), ("created in or after 2016", E_new)):
        mean, lo, hi, _ = an.cluster_bootstrap_ci(E, n_boot=10000, seed=42)
        t2.append({"model": m, "set": name, "n": len(E), "E": mean, "lo": lo, "hi": hi})
t2 = pd.DataFrame(t2)
t2.to_csv(OUT / "t2_without_py2_era.csv", index=False)
write_tex("rv2_t2", [f"{SHORT[r.model] if r.set.startswith('all') else ''} & {r.set} & {r.n} & {pct(r.E)} [{pct(r.lo)}, {pct(r.hi)}] \\\\" for r in t2.itertuples()])
ctxfault = {p for p in prs if (meta[p]["variants"]["N"]["mutation_description"].startswith("Context line") or not meta[p]["variants"]["N"]["n_sites"])
            if "mutation_description" in meta[p]["variants"]["N"]}
d0 = df[(df.temperature == 0.0) & (df.condition == "N") & (df.pv == "p1") & (df.y >= 0)]
for m in MODELS:
    s = d0[d0.model == m]
    NUM[f"rv2Nall{key(m)}"] = pct(s.y.mean())
    NUM[f"rv2Nadded{key(m)}"] = pct(s[~s.pr_id.isin(ctxfault)].y.mean())
NUM["rv2nctxfault"] = len(ctxfault)

# --------------------------------------------------------------------------- 6. context-limit runs
g = df[(df.model == "gpt-oss:20b") & df.has_run].copy()
g["tot"] = g.ptok.fillna(0) + g.etok.fillna(0)
at = g[g.tot >= 8192]
NUM["rv2n8192"] = len(at)
NUM["rv2n8192valid"] = int(at.parse_ok.sum())
NUM["rv2n8192length"] = int((at.done == "length").sum())

# --------------------------------------------------------------------------- 7. redesigned content-audit sheet (to be coded by the author)
print("audit sheet ...", flush=True)
inv = {}
for p in prs:
    v = meta[p]["variants"].get("T1p")
    if not v or v["no_op"]:
        continue
    d = {}
    for path, plan in v["renames"].items():
        for fn, mp in plan.items():
            for o, n in mp.items():
                d.setdefault(n, set()).add(o)
    inv[p] = d


def backmap(text, p):
    ambiguous = False
    for n, olds in sorted(inv.get(p, {}).items(), key=lambda kv: -len(kv[0])):
        if re.search(rf"\b{re.escape(n)}\b", text or ""):
            if len(olds) > 1:
                ambiguous = True
            text = re.sub(rf"\b{re.escape(n)}\b", "|".join(sorted(olds)), text)
    return text, ambiguous


def sample_events(cond_runs, per_pr=2, n=40, seed=7):
    rng = np.random.default_rng(seed)
    items = []
    for p, g_ in cond_runs.groupby("pr_id"):
        idx = rng.permutation(len(g_))[:per_pr]
        items += [g_.iloc[i] for i in idx]
    rng.shuffle(items)
    return items[:n]


m = "qwen3-coder:latest"
ev_rows = []
orig_major = {p: np.nanmean(arr(m, p, "orig")) for p in prs}
for c in ("T1p", "T3"):
    s = d07[(d07.model == m) & (d07.condition == c) & (d07.y == 1) & (~d07.noop)]
    s = s[s.pr_id.map(lambda p: orig_major[p] < 0.5)]
    for r in sample_events(s, n=40):
        ev_rows.append((c, r))
s = d07[(d07.model == m) & (d07.condition == "orig") & (d07.y == 1)]
s = s[s.pr_id.map(lambda p: orig_major[p] < 0.5)]
for r in sample_events(s, n=80, seed=11):
    ev_rows.append(("orig_control", r))
sheet, key_rows = [], []
for src, r in ev_rows:
    rec = runs[r.job_id]
    issues = (rec.get("parsed") or {}).get("blocking_issues") or []
    if not issues:
        continue
    b0 = issues[0]
    desc, amb = backmap(b0.get("description", ""), r.pr_id) if src == "T1p" else (b0.get("description", ""), False)
    sheet.append({"item": None, "pr_id": r.pr_id, "file": b0.get("file"), "line": b0.get("line"), "category_by_model": b0.get("category"),
                  "description_names_mapped_back": desc, "name_mapping_ambiguous": int(amb), "also_reported_in_other_orig_runs": "", "label": "", "diff_reference": "", "coder_note": ""})
    key_rows.append({"source": src, "job_id": r.job_id, "pr_id": r.pr_id})
order = RNG.permutation(len(sheet))
for k, i in enumerate(order):
    sheet[i]["item"] = f"A{k + 1:03d}"
    key_rows[i]["item"] = f"A{k + 1:03d}"
pd.DataFrame(sorted(sheet, key=lambda x: x["item"])).to_csv(AUD / "coding_sheet_blinded.csv", index=False)
pd.DataFrame(sorted(key_rows, key=lambda x: x["item"])).to_csv(AUD / "key_do_not_open_before_coding.csv", index=False)
pd.Series([k["source"] for k in key_rows]).value_counts().to_csv(AUD / "composition.csv")
(AUD / "README.md").write_text(
    "# Redesigned content audit (prepared, NOT coded)\n\n"
    "Sample: Qwen3-Coder tau=0.7 blocking issues from (a) T1' variant runs and (b) T3 variant runs on PRs whose original runs mostly approve (0->1 events), and "
    "(c) a control of original runs on the same kind of PRs (orig-vs-orig 0->1 events); at most 2 items per PR. Names in T1' descriptions are mapped back to the original identifiers "
    "(`name_mapping_ambiguous`=1 when a neutral name stood for several originals). The key file reveals the source; open it only after coding.\n\n"
    "Codebook labels: real_bug; non_blocking_style; hallucination; diff_misunderstanding; naming_readability; transform_artifact (the comment refers to the renamed/stripped form "
    "in a way that is only an artefact of the transformation); pre_existing (the same issue appears in the other original runs of the PR: fill `also_reported_in_other_orig_runs`); other_unclear.\n"
    "Second coder: 30 items for Cohen's kappa. Analyse with PR weights.\n", encoding="utf-8")
NUM["rv2auditn"] = len(sheet)

# --------------------------------------------------------------------------- macros
spell = {"0": "Zero", "1": "One", "2": "Two", "3": "Three", "4": "Four", "5": "Five", "6": "Six", "7": "Seven", "8": "Eight", "9": "Nine", "_": "", "'": "p", "-": "", " ": ""}
lines = []
for k, v in NUM.items():
    name = "".join(spell.get(ch, ch) for ch in k)
    lines.append("\\newcommand{\\" + name + "}{" + str(v) + "}")
(ROOT / "paper" / "numbers_review2.tex").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
json.dump({k: (float(v) if isinstance(v, (float, np.floating)) else v) for k, v in NUM.items()}, open(OUT / "numbers_review2.json", "w", encoding="utf-8"), indent=1)
print("done.", flush=True)
