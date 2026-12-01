"""
16_final_audit_C.py — verify the exact cross-fitting counts and the control interval quoted in the manuscript (Section 4.4).
Independent of scripts/15: recomputes stratum sizes per split from the raw run files.
"""
import glob
import itertools
import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sel = {json.loads(l)["instance_id"] for l in open(ROOT / "data/manifest/selected_prs.jsonl", encoding="utf-8")}
jobs = {}
for fn in ("jobs/jobs_full.jsonl", "jobs/jobs_t1p.jsonl"):
    for l in open(ROOT / fn, encoding="utf-8"):
        j = json.loads(l)
        jobs[j["job_id"]] = j
Y, SHA = {}, {}
for m in ("qwen3-coder_latest", "gpt-oss_20b"):
    for f in glob.glob(str(ROOT / "runs" / m / "*.json")):
        jid = os.path.splitext(os.path.basename(f))[0]
        j = jobs.get(jid)
        if not j or j["prompt_variant"] != "p1" or j.get("is_positive_control") or float(j["temperature"]) != 0.7 or j["pr_id"] not in sel:
            continue
        r = json.load(open(f, encoding="utf-8"))
        if not r.get("parse_ok") or not r.get("parsed"):
            y = np.nan
        else:
            p = r["parsed"]
            y = 1.0 if (p.get("verdict") == "request_changes" and p.get("blocking_issues")) else 0.0
        Y.setdefault((j["model"], j["pr_id"], j["condition"]), np.full(5, np.nan))[int(j["seed"]) - 101] = y
        SHA[(j["model"], j["pr_id"], j["condition"], int(j["seed"]))] = r.get("diff_sha256")

splits = list(itertools.combinations(range(5), 2))
TR = ("T1p", "T2", "T3", "T4")


def is_noop(m, p, c):
    return all(SHA.get((m, p, c, s)) == SHA.get((m, p, "orig", s)) for s in range(101, 106) if (m, p, c, s) in SHA)


def evaluate(m, entries):
    """returns per-split arrays: stratum code (-1 dropped, 0 approve, 1 mixed, 2 block), E"""
    S, E = [], []
    for p, c in entries:
        o, v = Y.get((m, p, "orig")), Y.get((m, p, c))
        if o is None or v is None:
            continue
        s_row, e_row = [], []
        for a, b in splits:
            rest = [i for i in range(5) if i not in (a, b)]
            ro, so, vv = o[rest], o[[a, b]], v
            ro, so, vv = ro[~np.isnan(ro)], so[~np.isnan(so)], vv[~np.isnan(vv)]
            if len(ro) < 2 or len(so) < 2 or len(vv) < 1:
                s_row.append(-1); e_row.append(np.nan)
                continue
            bb = np.mean([ro[i] != ro[j] for i in range(len(ro)) for j in range(i + 1, len(ro))])
            xx = np.mean([x != y for x in ro for y in vv])
            s_row.append(0 if so.sum() == 0 else (2 if so.sum() == 2 else 1))
            e_row.append(xx - bb)
        S.append(s_row); E.append(e_row)
    return np.array(S).T, np.array(E).T


out = {}
rng = np.random.default_rng(3)
for m in ("qwen3-coder:latest", "gpt-oss:20b"):
    app = [(p, "T1p") for p in sorted(sel) if (m, p, "T1p") in Y and not is_noop(m, p, "T1p")]
    ctl = [(p, c) for c in TR for p in sorted(sel) if (m, p, c) in Y and is_noop(m, p, c)]
    SA, EA = evaluate(m, app)
    SC, EC = evaluate(m, ctl)
    res = {"n_applied_PRs": len(app), "n_control_entries": len(ctl), "n_control_unique_PRs": len({p for p, _ in ctl})}
    res["exact_mean_stratum_sizes_applied"] = {k: round(float(np.mean((SA == lvl).sum(axis=1))), 2) for lvl, k in ((0, "approve"), (1, "mixed"), (2, "block"))}
    res["mean_dropped_per_split_applied"] = round(float(np.mean((SA == -1).sum(axis=1))), 2)
    res["PRs_dropped_in_at_least_one_split"] = int(((SA == -1).any(axis=0)).sum())
    # control mixed-stratum E with bootstrap over control entries
    nC = EC.shape[1]
    def mixed(w):
        vals = []
        for s in range(EC.shape[0]):
            mask = (SC[s] == 1) & ~np.isnan(EC[s])
            if (w * mask).sum() > 0:
                vals.append((w * np.where(mask, EC[s], 0)).sum() / (w * mask).sum())
        return np.mean(vals) if vals else np.nan
    obs = mixed(np.ones(nC))
    bs = [mixed(np.bincount(rng.integers(0, nC, nC), minlength=nC).astype(float)) for _ in range(2000)]
    res["control_mixed_E"] = round(float(obs), 4)
    res["control_mixed_CI"] = [round(float(np.nanpercentile(bs, 2.5)), 4), round(float(np.nanpercentile(bs, 97.5)), 4)]
    res["control_mixed_unique_PRs"] = len({ctl[i][0] for i in range(nC) if (SC[:, i] == 1).any()})
    out[m] = res
print(json.dumps(out, indent=1))
