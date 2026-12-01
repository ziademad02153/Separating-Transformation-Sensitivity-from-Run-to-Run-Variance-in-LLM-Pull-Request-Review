"""21_dev013_analysis.py -- DEV-013 sensitivity analysis (rule fixed in DEVIATIONS.md DEV-013).
E = mean over applied PRs of (X_p - B_p); X_p over all (original run, variant run) pairs, B_p over all pairs of original runs; valid runs only;
cluster bootstrap over PRs, 10,000 resamples, percentile 95% CI. Settings: (a) new originals + new T1' ; (b) new originals vs old T1' ; (c) old originals vs new T1' ; (d) old/old (reproduces Table 9)."""
import glob, json, os
from collections import Counter
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "dev013"; OUT.mkdir(parents=True, exist_ok=True)
def load(dirn, new):
    Y = {}; meta = Counter(); nvalid = Counter()
    for f in glob.glob(str(ROOT / dirn / "qwen3-coder_latest" / "*.json")):
        r = json.load(open(f, encoding="utf-8"))
        if r["temperature"] != 0.7 or r["prompt_variant"] != "p1" or r["condition"] not in ("orig", "T1p"): continue
        if new is False and (r["pr_id"] is None): continue
        ok = r.get("parse_ok") and r.get("parsed")
        y = np.nan if not ok else float(r["parsed"].get("verdict") == "request_changes" and bool(r["parsed"].get("blocking_issues")))
        Y.setdefault((r["pr_id"], r["condition"]), {})[int(r["seed"])] = y
        nvalid[(r["condition"], bool(ok))] += 1
        if new: meta[(r.get("ollama_version"), r.get("model_digest"))] += 1
    return Y, meta, nvalid
old, _, nv_old = load("runs", False); new, meta, nv_new = load("runs_dev013", True)
prs = sorted({p for p, c in new if c == "T1p"})
print("PRs", len(prs), "meta", dict(meta), "valid new", dict(nv_new))
def vals(D, p, c): return np.array([v for v in D.get((p, c), {}).values() if not np.isnan(v)])
def Ep(Do, Dv, p):
    o, v = vals(Do, p, "orig"), vals(Dv, p, "T1p")
    if len(o) < 2 or len(v) < 1: return np.nan, np.nan, np.nan
    B = np.mean([o[i] != o[j] for i in range(len(o)) for j in range(i + 1, len(o))])
    X = np.mean([a != b for a in o for b in v]); return X - B, B, X
rng = np.random.default_rng(13); rows = []
for name, Do, Dv in (("(a) new orig + new T1p [DEV-013 primary]", new, new), ("(b) new orig vs old T1p", new, old), ("(c) old orig vs new T1p", old, new), ("(d) old orig + old T1p [Table 9]", old, old)):
    arr = np.array([Ep(Do, Dv, p) for p in prs]); ok = ~np.isnan(arr[:, 0]); a = arr[ok]
    bs = np.array([a[rng.integers(0, len(a), len(a)), 0].mean() for _ in range(10000)])
    lo, hi = np.percentile(bs, [2.5, 97.5])
    pv = min(1.0, 2 * min((bs <= 0).mean(), (bs >= 0).mean()))
    rows.append({"setting": name, "n_prs": int(ok.sum()), "B": a[:, 1].mean() * 100, "X": a[:, 2].mean() * 100, "E": a[:, 0].mean() * 100, "ci_lo": lo * 100, "ci_hi": hi * 100, "p_boot": pv,
                 "PRs_E>0": int((a[:, 0] > 1e-12).sum()), "PRs_E=0": int((abs(a[:, 0]) <= 1e-12).sum()), "PRs_E<0": int((a[:, 0] < -1e-12).sum())})
t = pd.DataFrame(rows); t.to_csv(OUT / "dev013_results.csv", index=False)
print(t.round(2).to_string(index=False))
json.dump({"meta": {str(k): v for k, v in meta.items()}, "valid_new": {str(k): v for k, v in nv_new.items()}, "valid_old_orig_t1p": {str(k): v for k, v in nv_old.items()}}, open(OUT / "dev013_run_meta.json", "w"), indent=1)
