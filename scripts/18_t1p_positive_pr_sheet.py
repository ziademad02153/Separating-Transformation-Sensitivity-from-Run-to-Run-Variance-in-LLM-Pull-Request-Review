"""
18_t1p_positive_pr_sheet.py -- coding sheet for the PRs with positive excess flip E_p > 0 under T1' (Qwen3-Coder, tau=0.7, applied PRs).

Items: the first blocking issue of every blocking run of the T1' variant, plus the first blocking issue of every blocking
original run of the same PRs. T1' neutral names in descriptions are mapped back to the original identifiers, so that
descriptions of both sources look alike (condition is not visible in the text). Source is in a separate key file.
E_p = X_p - B_p from valid runs (X: all original-vs-variant run pairs; B: all pairs of original runs).
Output: results/audit_t1p_positive/{coding_sheet_blinded.csv, key_do_not_open_before_coding.csv, E_p_all_prs.csv, README.md}
"""
import glob
import json
import os
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "audit_t1p_positive"
OUT.mkdir(parents=True, exist_ok=True)
M = "qwen3-coder:latest"
sel = [json.loads(l)["instance_id"] for l in open(ROOT / "data/manifest/selected_prs.jsonl", encoding="utf-8")]
jobs = {}
for fn in ("jobs/jobs_full.jsonl", "jobs/jobs_t1p.jsonl"):
    for l in open(ROOT / fn, encoding="utf-8"):
        j = json.loads(l)
        jobs[j["job_id"]] = j
runs, Y = {}, {}
for f in glob.glob(str(ROOT / "runs" / "qwen3-coder_latest" / "*.json")):
    jid = os.path.splitext(os.path.basename(f))[0]
    j = jobs.get(jid)
    if not j or j["prompt_variant"] != "p1" or j.get("is_positive_control") or float(j["temperature"]) != 0.7 or j["condition"] not in ("orig", "T1p"):
        continue
    r = json.load(open(f, encoding="utf-8"))
    runs[jid] = r
    if r.get("parse_ok") and r.get("parsed"):
        p = r["parsed"]
        y = 1.0 if (p.get("verdict") == "request_changes" and p.get("blocking_issues")) else 0.0
    else:
        y = np.nan
    Y.setdefault((j["pr_id"], j["condition"]), {})[int(j["seed"])] = (y, jid)

rows, items, key = [], [], []
for p in sel:
    meta = json.load(open(ROOT / "data/variants" / p / "meta.json", encoding="utf-8"))["variants"]["T1p"]
    if meta["no_op"] or (p, "orig") not in Y or (p, "T1p") not in Y:
        continue
    o = [v[0] for v in Y[(p, "orig")].values() if not np.isnan(v[0])]
    v_ = [v[0] for v in Y[(p, "T1p")].values() if not np.isnan(v[0])]
    if len(o) < 2 or not v_:
        continue
    B = np.mean([o[i] != o[j] for i in range(len(o)) for j in range(i + 1, len(o))])
    X = np.mean([a != b for a in o for b in v_])
    rows.append({"pr_id": p, "B_p": B, "X_p": X, "E_p": X - B, "orig_block_rate": np.mean(o), "var_block_rate": np.mean(v_)})
df = pd.DataFrame(rows)
df.to_csv(OUT / "E_p_all_prs.csv", index=False)
pos = df[df.E_p > 1e-12].pr_id.tolist()
print("applied PRs", len(df), "E_p>0:", len(pos), "zero:", int((df.E_p.abs() <= 1e-12).sum()), "neg:", int((df.E_p < -1e-12).sum()))

for p in pos:
    meta = json.load(open(ROOT / "data/variants" / p / "meta.json", encoding="utf-8"))["variants"]["T1p"]
    inv = {}
    for path, plan in meta["renames"].items():
        for fn, mp in plan.items():
            for o_, n_ in mp.items():
                inv.setdefault(n_, set()).add(o_)
    origs = {o_ for s in inv.values() for o_ in s}

    def back(text):
        amb = False
        for n_, olds in sorted(inv.items(), key=lambda kv: -len(kv[0])):
            if re.search(rf"\b{re.escape(n_)}\b", text or ""):
                amb |= len(olds) > 1
                text = re.sub(rf"\b{re.escape(n_)}\b", "|".join(sorted(olds)), text)
        return text, amb

    for cond in ("T1p", "orig"):
        for seed, (y, jid) in sorted(Y[(p, cond)].items()):
            if y != 1.0:
                continue
            iss = runs[jid]["parsed"]["blocking_issues"][0]
            desc, amb = back(iss.get("description", ""))
            ment = int(any(re.search(rf"\b{re.escape(o_)}\b", desc) for o_ in origs))
            items.append({"pr_id": p, "seed_hidden": seed, "file": iss.get("file"), "line": iss.get("line"), "category_by_model": iss.get("category"),
                          "description_names_mapped_back": desc, "name_mapping_ambiguous": int(amb), "auto_mentions_renamed_identifier": ment,
                          "mentions_renamed_identifier": "", "claims_undefined_or_shadowing": "", "aliasing": "", "genuine_defect": "", "other": "", "coder_note": ""})
            key.append({"source": cond, "job_id": jid, "pr_id": p})
rng = np.random.default_rng(18)
order = rng.permutation(len(items))
sheet, keyo = [], []
for k, i in enumerate(order):
    it = dict(items[i]); it["item"] = f"P{k + 1:03d}"; it.pop("seed_hidden")
    sheet.append(it); keyo.append({**key[i], "item": it["item"]})
cols = ["item", "pr_id", "file", "line", "category_by_model", "description_names_mapped_back", "name_mapping_ambiguous", "auto_mentions_renamed_identifier",
        "mentions_renamed_identifier", "claims_undefined_or_shadowing", "aliasing", "genuine_defect", "other", "coder_note"]
pd.DataFrame(sorted(sheet, key=lambda x: x["item"]))[cols].to_csv(OUT / "coding_sheet_blinded.csv", index=False)
pd.DataFrame(sorted(keyo, key=lambda x: x["item"])).to_csv(OUT / "key_do_not_open_before_coding.csv", index=False)
(OUT / "README.md").write_text(
    f"# Coding sheet: PRs with E_p > 0 under T1' (Qwen3-Coder, tau=0.7)\n\n{len(pos)} PRs; {len(sheet)} items = first blocking issue of each blocking T1' run and each blocking original run of those PRs, "
    "shuffled; names in T1' descriptions mapped back to original identifiers. The key file reveals the source and must not be opened before coding.\n\n"
    "Columns to fill (1/0): mentions_renamed_identifier; claims_undefined_or_shadowing (the issue says a name is undefined, shadowed or reused); aliasing (the issue depends on two names that "
    "the renamer made equal or confusable); genuine_defect (a real problem in the original code or change); other. `auto_mentions_renamed_identifier` is a mechanical pre-fill "
    "(original identifier of any renamed local appears in the description).\n", encoding="utf-8")
print(len(sheet), "items")
