"""
16_final_audit_A.py — integrity and independent-recomputation checks (final pre-submission audit).
Part A: (1) frozen-manifest verification, (2) run/job/variant integrity, (3) independent re-implementation of the primary estimate.
Writes results/audit_final/A_report.json and prints a summary. Read-only with respect to data and runs.
"""
import glob
import hashlib
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "audit_final"
OUT.mkdir(parents=True, exist_ok=True)
R = {}


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# --------------------------------------------------------------------------- 1. frozen manifest
man = json.load(open(ROOT / "data/manifest/MANIFEST.json", encoding="utf-8"))
mismatch, missing, ok = [], [], 0
for rel, h in man.items():
    p = ROOT / rel.replace("\\", "/")
    if not p.exists():
        missing.append(rel)
    elif sha(p) != h:
        mismatch.append(rel)
    else:
        ok += 1
R["manifest"] = {"entries": len(man), "match": ok, "mismatch": mismatch, "missing_count": len(missing), "missing_examples": missing[:5]}
non_run_missing = [m for m in missing if not m.startswith("runs")]
R["manifest"]["missing_non_runs"] = non_run_missing

# --------------------------------------------------------------------------- 2. integrity of jobs, runs and variants
jobs = {}
all_ids = []
for fn in ("jobs/jobs_full.jsonl", "jobs/jobs_t1p.jsonl"):
    for line in open(ROOT / fn, encoding="utf-8"):
        j = json.loads(line)
        if j["model"] in ("qwen3-coder:latest", "gpt-oss:20b"):
            jobs[j["job_id"]] = j
            all_ids.append(j["job_id"])
files = {}
for d in ("qwen3-coder_latest", "gpt-oss_20b"):
    for f in glob.glob(str(ROOT / "runs" / d / "*.json")):
        files[os.path.splitext(os.path.basename(f))[0]] = f
missing_runs = [j for j in jobs if j not in files]
extra = [f for f in files if f not in jobs]
R["jobs"] = {"jobs": len(jobs), "run_files": len(files), "jobs_without_run": len(missing_runs), "run_files_without_job": len(extra)}
dups = [k for k, v in Counter(all_ids).items() if v > 1]
R["jobs"]["duplicate_ids"] = len(dups)

sel = {json.loads(l)["instance_id"]: json.loads(l) for l in open(ROOT / "data/manifest/selected_prs.jsonl", encoding="utf-8")}
bad_sha, bad_opts, bad_ids, bad_model = [], [], [], []
diff_sha_cache = {}
seed_ok = 0
for jid, j in jobs.items():
    f = files.get(jid)
    if not f:
        continue
    r = json.load(open(f, encoding="utf-8"))
    if r["job_id"] != jid or r["pr_id"] != j["pr_id"] or r["condition"] != j["condition"] or r["model"] != j["model"]:
        bad_ids.append(jid)
    if int(r["seed"]) != int(j["seed"]) or float(r["temperature"]) != float(j["temperature"]):
        bad_opts.append(jid)
    else:
        seed_ok += 1
    cond = j["condition"]
    vp = ROOT / "data/variants" / j["pr_id"] / f"{cond}.diff"
    if j["pr_id"] in sel and (j["prompt_variant"] == "p1") and not j.get("is_positive_control") and vp.exists():
        key = (j["pr_id"], cond)
        if key not in diff_sha_cache:
            diff_sha_cache[key] = hashlib.sha256(vp.read_text(encoding="utf-8").encode("utf-8")).hexdigest()
        if r.get("diff_sha256") != diff_sha_cache[key]:
            bad_sha.append(jid)
R["runs_integrity"] = {"id_mismatch": len(bad_ids), "seed_or_tau_mismatch": len(bad_opts), "diff_sha_mismatch_primary": len(bad_sha), "diff_sha_examples": bad_sha[:3]}

# variants: meta sha equals file sha; orig diff equals manifest diff; line counts equal for all T1'
v_bad, struct_bad, nonident = [], [], 0
for p, pr in sel.items():
    meta = json.loads((ROOT / "data/variants" / p / "meta.json").read_text(encoding="utf-8"))
    for cond, mv in meta["variants"].items():
        fp = ROOT / "data/variants" / p / f"{cond}.diff"
        if not fp.exists():
            continue
        h = hashlib.sha256(fp.read_text(encoding="utf-8").encode("utf-8")).hexdigest()
        if h != mv["sha256"]:
            v_bad.append((p, cond))
    o = (ROOT / "data/variants" / p / "orig.diff").read_text(encoding="utf-8")
    if o != pr["diff"].replace("\r\n", "\n") and o.replace("\r\n", "\n") != pr["diff"]:
        struct_bad.append(p)
    t = (ROOT / "data/variants" / p / "T1p.diff").read_text(encoding="utf-8").split("\n")
    ol = o.split("\n")
    if len(t) != len(ol) or any(a[:1] != b[:1] for a, b in zip(t, ol)):
        struct_bad.append(p + ":T1p")
R["variants"] = {"meta_sha_mismatch": len(v_bad), "orig_diff_mismatch_or_T1p_structure": len(struct_bad), "examples": (v_bad + struct_bad)[:3]}

# --------------------------------------------------------------------------- 3. independent recomputation of E (tau = 0.7)
orig_diff_sha = {}
Y = defaultdict(dict)   # (model, pr, cond) -> {seed: y}
for jid, j in jobs.items():
    if j["prompt_variant"] != "p1" or j.get("is_positive_control") or float(j["temperature"]) != 0.7 or j["pr_id"] not in sel:
        continue
    f = files.get(jid)
    if not f:
        continue
    r = json.load(open(f, encoding="utf-8"))
    if j["condition"] == "orig":
        orig_diff_sha[(j["model"], j["pr_id"])] = r.get("diff_sha256")
    if not r.get("parse_ok") or not r.get("parsed"):
        y = None
    else:
        p = r["parsed"]
        y = 1 if (p.get("verdict") == "request_changes" and len(p.get("blocking_issues", [])) >= 1) else 0
    Y[(j["model"], j["pr_id"], j["condition"])][int(j["seed"])] = (y, r.get("diff_sha256"))


def E_pr(m, pr, cond):
    o = [v[0] for v in Y[(m, pr, "orig")].values() if v[0] is not None]
    vv = Y.get((m, pr, cond), {})
    v = [x[0] for x in vv.values() if x[0] is not None]
    if len(o) < 2 or not v:
        return None
    b = np.mean([o[i] != o[j] for i in range(len(o)) for j in range(i + 1, len(o))])
    x = np.mean([a != c for a in o for c in v])
    return x - b


ref = {}
import csv
for r_ in csv.DictReader(open(ROOT / "results/paper/primary_applied_tau07.csv", encoding="utf-8")):
    ref[(r_["model"], r_["cond"])] = r_
res = []
for m in ("qwen3-coder:latest", "gpt-oss:20b"):
    for cond, alias in (("T1p", "T1p"), ("T2", "T2"), ("T3", "T3"), ("T4", "T4")):
        Es = []
        for pr in sel:
            vv = Y.get((m, pr, cond), {})
            if not vv:
                continue
            same = all(x[1] == orig_diff_sha[(m, pr)] for x in vv.values())     # no-op: identical diff text
            if same:
                continue
            e = E_pr(m, pr, cond)
            if e is not None:
                Es.append(e)
        Es = np.array(Es)
        rng = np.random.default_rng(1)
        boot = Es[rng.integers(0, len(Es), (4000, len(Es)))].mean(axis=1)
        lo, hi = np.percentile(boot, [2.5, 97.5])
        rr = ref[(m, alias)]
        res.append({"model": m, "cond": cond, "n_mine": len(Es), "n_ref": int(rr["n_prs"]), "E_mine": float(Es.mean()), "E_ref": float(rr["mean_E"]),
                    "lo_mine": float(lo), "lo_ref": float(rr["ci_low"]), "hi_mine": float(hi), "hi_ref": float(rr["ci_high"])})
R["independent_E"] = res
R["independent_E_max_abs_diff_E"] = max(abs(x["E_mine"] - x["E_ref"]) for x in res)
R["independent_E_n_equal"] = all(x["n_mine"] == x["n_ref"] for x in res)
R["independent_E_max_ci_diff"] = max(max(abs(x["lo_mine"] - x["lo_ref"]), abs(x["hi_mine"] - x["hi_ref"])) for x in res)

json.dump(R, open(OUT / "A_report.json", "w", indent=1) if False else open(OUT / "A_report.json", "w"), indent=1, default=str)
print(json.dumps({k: (v if k != "independent_E" else "see file") for k, v in R.items()}, indent=1, default=str)[:3500])
