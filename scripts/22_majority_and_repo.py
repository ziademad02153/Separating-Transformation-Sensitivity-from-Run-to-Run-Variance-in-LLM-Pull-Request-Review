"""22_majority_and_repo.py -- post hoc (DEV-012 addendum, 2026-12-01).
(1) Majority vote: does the T1' effect survive if each condition's verdict is the majority of its five runs? Uses the two independent sets of
    five original runs for Qwen3-Coder (main batch and DEV-013 batch) to estimate the majority-level noise floor.
    B_maj = share of PRs whose majority verdict differs between the two original batches;
    X_maj = share of PRs whose original-majority differs from the T1'-majority (mean of the same-batch pairs: old/old and new/new);
    E_maj = X_maj - B_maj, cluster bootstrap over PRs (10,000).
(2) Repository-cluster bootstrap of the primary Qwen3-Coder T1' and T3 estimates (resampling the 9 repositories), as a sensitivity check."""
import glob, json, os
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "review"
def load(d):
    Y = {}
    for f in glob.glob(str(ROOT / d / "qwen3-coder_latest" / "*.json")):
        r = json.load(open(f, encoding="utf-8"))
        if r["temperature"] != 0.7 or r["prompt_variant"] != "p1" or r["condition"] not in ("orig", "T1p", "T3"): continue
        ok = r.get("parse_ok") and r.get("parsed")
        y = np.nan if not ok else float(r["parsed"].get("verdict") == "request_changes" and bool(r["parsed"].get("blocking_issues")))
        Y.setdefault((r["pr_id"], r["condition"]), {})[int(r["seed"])] = y
    return Y
old, new = load("runs"), load("runs_dev013")
prs = sorted({p for p, c in new if c == "T1p"})
def maj(D, p, c):
    v = np.array([x for x in D.get((p, c), {}).values() if not np.isnan(x)])
    if len(v) == 0 or v.sum() * 2 == len(v): return np.nan
    return float(v.sum() * 2 > len(v))
rows = []
for p in prs:
    mo, mn, vo, vn = maj(old, p, "orig"), maj(new, p, "orig"), maj(old, p, "T1p"), maj(new, p, "T1p")
    if np.isnan([mo, mn, vo, vn]).any(): continue
    rows.append((p, float(mo != mn), (float(mo != vo) + float(mn != vn)) / 2, mo, mn, vo, vn))
d = pd.DataFrame(rows, columns=["pr", "B", "X", "mo", "mn", "vo", "vn"])
rng = np.random.default_rng(22)
e = (d.X - d.B).to_numpy()
bs = np.array([e[rng.integers(0, len(e), len(e))].mean() for _ in range(10000)])
res = {"n_prs": len(d), "B_maj": d.B.mean(), "X_maj": d.X.mean(), "E_maj": e.mean(), "ci": list(np.percentile(bs, [2.5, 97.5])),
       "p_boot": float(min(1, 2 * min((bs <= 0).mean(), (bs >= 0).mean()))),
       "prs_orig_majority_block_old": int(d.mo.sum()), "prs_T1p_majority_block_old": int(d.vo.sum()),
       "prs_orig_majority_block_new": int(d.mn.sum()), "prs_T1p_majority_block_new": int(d.vn.sum())}
# repo-cluster bootstrap on the primary (old) data, per-run-pair estimator as in the paper
sel = {json.loads(l)["instance_id"]: json.loads(l)["repo"] for l in open(ROOT / "data/manifest/selected_prs.jsonl", encoding="utf-8")}
def Ep(D, p, c):
    o = np.array([x for x in D.get((p, "orig"), {}).values() if not np.isnan(x)]); v = np.array([x for x in D.get((p, c), {}).values() if not np.isnan(x)])
    if len(o) < 2 or len(v) < 1: return np.nan
    return np.mean([a != b for a in o for b in v]) - np.mean([o[i] != o[j] for i in range(len(o)) for j in range(i + 1, len(o))])
noop = {}
for c in ("T1p", "T3"):
    ap = [p for p in sel if not json.load(open(ROOT / "data/variants" / p / "meta.json", encoding="utf-8"))["variants"][c]["no_op"]]
    ep = pd.DataFrame([(p, sel[p], Ep(old, p, c)) for p in ap], columns=["pr", "repo", "E"]).dropna()
    repos = ep.repo.unique(); g = {r: ep[ep.repo == r].E.to_numpy() for r in repos}
    b = []
    for _ in range(10000):
        pick = rng.choice(repos, len(repos)); b.append(np.concatenate([g[r] for r in pick]).mean())
    res[f"repo_boot_{c}"] = {"E": ep.E.mean(), "ci": list(np.percentile(b, [2.5, 97.5])), "n_prs": len(ep), "n_repos": len(repos)}
json.dump(res, open(OUT / "majority_vote_and_repo_bootstrap.json", "w"), indent=1, default=float)
print(json.dumps(res, indent=1, default=float))
