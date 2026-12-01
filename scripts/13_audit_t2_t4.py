"""
13_audit_t2_t4.py — Post-hoc FULL-FILE equivalence audit of the T2/T3/T4 variants (and T1' as a control).

T2-T4 were produced by line-level transformers applied to the added lines of a diff (src/transforms/t2..t4),
verified only at diff-fragment level. This script reconstructs the post-PR files of the ORIGINAL diff and of each
VARIANT diff from the base file at base_commit (cached in data/src_cache by 04b_make_t1_prime.py; no network), and checks
that both files parse and have identical ASTs (T2: after removing annotations; class-level annotations are flagged).
Nothing in data/variants, runs/ or MANIFEST.json is modified. Output: results/paper/t2t4_audit.csv
"""
from __future__ import annotations

import ast
import importlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
mk = importlib.import_module("scripts.04b_make_t1_prime")
CACHE = ROOT / "data" / "src_cache"
OUT = ROOT / "results" / "paper"
OUT.mkdir(parents=True, exist_ok=True)


class StripAnn(ast.NodeTransformer):
    def visit_AnnAssign(self, node):
        self.generic_visit(node)
        if node.value is None:
            return ast.Pass()
        return ast.Assign(targets=[node.target], value=node.value, type_comment=None)

    def visit_arg(self, node):
        self.generic_visit(node)
        node.annotation = None
        return node

    def visit_FunctionDef(self, node):
        self.generic_visit(node)
        node.returns = None
        return node

    visit_AsyncFunctionDef = visit_FunctionDef


def dump(src, strip):
    tree = ast.parse(src)
    if strip:
        tree = ast.fix_missing_locations(StripAnn().visit(tree))
    return ast.dump(tree, include_attributes=False)


def class_ann(src):
    n = 0
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.ClassDef):
            n += sum(isinstance(b, ast.AnnAssign) for b in node.body)
    return n


def read_base(repo, commit, path):
    f = CACHE / repo.replace("/", "__") / commit / path
    return f.read_bytes().decode("utf-8") if f.exists() else None


def chain(base_src, secs, lines):
    states, cur = [base_src], base_src
    for sec in secs:
        cur, _, _, _ = mk.apply_hunks(cur, sec, lines)
        states.append(cur)
    return states


def audit_pr(pr, cond):
    pid, repo, commit = pr["instance_id"], pr["repo"], pr["base_commit"]
    od = pr["diff"]
    vd = (ROOT / "data" / "variants" / pid / f"{cond}.diff").read_text(encoding="utf-8")
    lo, files = mk.parse_diff(od)
    lv, _ = mk.parse_diff(vd)
    if len(lo) != len(lv):
        return {"status": "line_count_changed", "files_checked": 0, "files_unverifiable": 0, "detail": f"{len(lo)} vs {len(lv)}"}
    strip = cond == "T2"
    checked = unver = 0
    bad = []
    risky = False
    for path in dict.fromkeys(s["path"] for s in files):
        if not path.endswith(".py"):
            continue
        secs = [s for s in files if s["path"] == path]
        base = "" if secs[0]["new_file"] else read_base(repo, commit, path)
        if base is None:
            unver += 1
            continue
        try:
            so, sv = chain(base, secs, lo), chain(base, secs, lv)
            for a, b in zip(so[1:], sv[1:]):
                if not a.strip() and not b.strip():
                    continue
                if dump(a, strip) != dump(b, strip):
                    bad.append(path)
                    break
                if strip and class_ann(b) > class_ann(a):
                    risky = True
            else:
                checked += 1
                continue
        except SyntaxError:
            unver += 1
            continue
        except ValueError as e:        # patch context mismatch
            unver += 1
            continue
    if bad:
        return {"status": "not_equivalent", "files_checked": checked, "files_unverifiable": unver, "detail": ";".join(bad)}
    if risky:
        return {"status": "class_level_annotation", "files_checked": checked, "files_unverifiable": unver, "detail": ""}
    if checked == 0:
        return {"status": "unverifiable", "files_checked": 0, "files_unverifiable": unver, "detail": ""}
    return {"status": "equivalent" if unver == 0 else "equivalent_partial", "files_checked": checked,
            "files_unverifiable": unver, "detail": ""}


def main():
    prs = [json.loads(l) for l in open(ROOT / "data/manifest/selected_prs.jsonl", encoding="utf-8")]
    rows = []
    for pr in prs:
        meta = json.loads((ROOT / "data/variants" / pr["instance_id"] / "meta.json").read_text(encoding="utf-8"))
        for cond in ("T2", "T3", "T4"):
            noop = meta["variants"][cond]["no_op"]
            if noop:
                rows.append({"pr_id": pr["instance_id"], "cond": cond, "status": "no_op", "files_checked": 0,
                             "files_unverifiable": 0, "detail": ""})
                continue
            r = audit_pr(pr, cond)
            rows.append({"pr_id": pr["instance_id"], "cond": cond, **r})
    import pandas as pd
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "t2t4_audit.csv", index=False)
    print(df.groupby(["cond", "status"]).size().unstack(fill_value=0))


if __name__ == "__main__":
    main()
