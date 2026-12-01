"""
04b_make_t1_prime.py — Generate T1' variants (DEV-010) from FULL files at base_commit.

For every PR in the manifest and every .py file in its diff:
  1. fetch the base file at base_commit from raw.githubusercontent.com (cached in data/src_cache/)
  2. apply the PR hunks to obtain the post-PR file (context/removed lines must match exactly)
  3. plan renames for functions touched by the diff, with ONE mapping shared by base and post
  4. strict V2 on both pairs (src/transforms/t1_prime.strict_equiv); file left unchanged if it fails
  5. project the renamed base/post lines back onto the ORIGINAL diff lines, so hunk headers,
     line counts and +/-/context structure are identical to orig; only identifiers differ
Writes data/variants/<pr>/T1p.diff, meta.json["variants"]["T1p"], and
results/T1p_generation_report.json (G3 gate statistics). Original T1.diff is never touched.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.transforms.t1_prime import (FileScopes, apply_plan, load_wordlist,  # noqa: E402
                                     plan_renames_multi, split_lines, strict_equiv)

HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
CACHE = ROOT / "data" / "src_cache"
CR, LF = chr(13), chr(10)
EOL = CR + LF


# ----------------------------------------------------------------------------- fetching

def fetch_base(client: httpx.Client, repo: str, commit: str, path: str) -> str | None:
    dst = CACHE / repo.replace("/", "__") / commit / path
    if dst.exists():
        return dst.read_bytes().decode("utf-8")
    url = f"https://raw.githubusercontent.com/{repo}/{commit}/{path}"
    for attempt in range(4):
        try:
            r = client.get(url)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(r.content)
            return r.content.decode("utf-8")
        except (httpx.HTTPError, UnicodeDecodeError):
            time.sleep(2 * (attempt + 1))
    return None


# ----------------------------------------------------------------------------- diff handling

def parse_diff(diff: str):
    """Return list of file sections: {path, start, end (line idx in diff), hunks:[(hdr_idx, a, b, c, d)]}."""
    lines = diff.split("\n")
    files, cur = [], None
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("--- ") and i + 1 < len(lines) and lines[i + 1].startswith("+++ "):
            path = lines[i + 1][4:].split("\t")[0].strip()
            path = path[2:] if path.startswith("b/") else path
            src = ln[4:].split("\t")[0].strip()
            cur = {"path": path, "new_file": src == "/dev/null", "hunks": []}
            files.append(cur)
            i += 2
            continue
        m = HUNK.match(ln)
        if m and cur is not None:
            a, b, c, d = (int(m.group(1)), int(m.group(2) or 1), int(m.group(3)), int(m.group(4) or 1))
            body, j, ra, rc = [], i + 1, b, d
            while j < len(lines) and (ra > 0 or rc > 0):
                t = lines[j]
                if t.startswith("\\"):
                    j += 1
                    continue
                kind = t[:1] if t[:1] in (" ", "-", "+") else " "
                body.append((j, kind))
                if kind in (" ", "-"):
                    ra -= 1
                if kind in (" ", "+"):
                    rc -= 1
                j += 1
            cur["hunks"].append({"a": a, "c": c, "body": body})
            i = j
            continue
        i += 1
    return lines, files


def apply_hunks(base_src: str, sec, lines):
    """Build post file; return (post_src, line_map {diff_idx: (kind, base_ln, post_ln)}, base_changed, post_changed)."""
    base = split_lines(base_src)
    out, bi = [], 0                      # bi: 0-based index into base
    line_map, bchg, pchg = {}, set(), set()
    for h in sec["hunks"]:
        start = h["a"] - 1 if h["a"] > 0 else 0
        if start < bi:
            raise ValueError("overlapping hunks")
        out.extend(base[bi:start])
        bi = start
        for idx, kind in h["body"]:
            text = lines[idx][1:] if lines[idx][:1] in (" ", "-", "+") else lines[idx]
            if kind in (" ", "-"):
                if bi >= len(base) or base[bi].rstrip("\r\n") != text.rstrip("\r"):
                    raise ValueError(f"context mismatch at base line {bi + 1}")
                b_ln = bi + 1
                bi += 1
            else:
                b_ln = None
            if kind == " ":
                out.append(base[b_ln - 1])
                line_map[idx] = (kind, b_ln, len(out))
            elif kind == "+":
                out.append(text + "\n")
                line_map[idx] = (kind, None, len(out))
                pchg.add(len(out))
            else:
                line_map[idx] = (kind, b_ln, None)
                bchg.add(b_ln)
    out.extend(base[bi:])
    return "".join(out), line_map, bchg, pchg


# ----------------------------------------------------------------------------- per PR

def process(pr: dict, client: httpx.Client, wordlist: list[str]) -> dict:
    """Diff sections for the same path are successive commits: section i maps state i -> i+1."""
    pid, repo, commit, diff = pr["instance_id"], pr["repo"], pr["base_commit"], pr["diff"]
    lines, files = parse_diff(diff)
    new_lines = list(lines)
    rep = {"pr_id": pid, "files": [], "renames": {}}
    paths = list(dict.fromkeys(sec["path"] for sec in files))
    for path in paths:
        secs = [sec for sec in files if sec["path"] == path]
        fr = {"path": path, "n_sections": len(secs), "status": None}
        rep["files"].append(fr)
        if not path.endswith(".py"):
            fr["status"] = "non_python"
            continue
        base_src = "" if secs[0]["new_file"] else fetch_base(client, repo, commit, path)
        if base_src is None:
            fr["status"] = "fetch_failed"
            continue
        states, lmaps, chg = [base_src], [], [set()]
        try:
            for sec in secs:
                post, lmap, bchg, pchg = apply_hunks(states[-1], sec, lines)
                chg[-1] |= bchg
                chg.append(set(pchg))
                states.append(post)
                lmaps.append(lmap)
        except ValueError as e:
            fr["status"], fr["detail"] = "patch_failed", str(e)
            continue
        try:
            scopes = [FileScopes(st) if st.strip() else None for st in states]
        except SyntaxError as e:
            fr["status"], fr["detail"] = "parse_failed", str(e)
            continue
        plan = plan_renames_multi(list(zip(scopes, chg)), wordlist)
        if not plan:
            fr["status"] = "no_eligible_locals"
            continue
        renamed, why = [], ""
        for st, fs in zip(states, scopes):
            if fs is None:
                renamed.append(split_lines(st))
                continue
            new_st, _ = apply_plan(fs, plan)
            ok, w = strict_equiv(st, new_st)
            if not ok:
                why = w
                break
            renamed.append(split_lines(new_st))
        if why:
            fr["status"], fr["detail"] = "v2_failed", why
            continue
        proposed, bad = {}, ""
        for i, lmap in enumerate(lmaps):
            prev, nxt = renamed[i], renamed[i + 1]
            for idx, (kind, b_ln, p_ln) in lmap.items():
                txt = (nxt[p_ln - 1] if p_ln else prev[b_ln - 1]).rstrip(EOL)
                if kind == " " and prev[b_ln - 1].rstrip(EOL) != txt:
                    bad = f"context line differs between states at {b_ln}"
                    break
                proposed[idx] = kind + txt + (CR if lines[idx].endswith(CR) else "")
            if bad:
                break
        if bad:
            fr["status"], fr["detail"] = "v2_failed", bad
            continue
        changed = sum(proposed[i] != lines[i] for i in proposed)
        for i, t in proposed.items():
            new_lines[i] = t
        fr["status"] = "renamed" if changed else "renamed_outside_diff"
        fr["visible_lines_changed"] = changed
        rep["renames"][path] = plan
    rep["diff"] = LF.join(new_lines)
    rep["n_visible_lines_changed"] = sum(f.get("visible_lines_changed", 0) for f in rep["files"])
    rep["no_op"] = rep["diff"] == diff
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="data/manifest/selected_prs.jsonl")
    ap.add_argument("--variants", default="data/variants")
    ap.add_argument("--report", default="results/T1p_generation_report.json")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()

    prs = [json.loads(l) for l in open(ROOT / args.manifest, encoding="utf-8")]
    wordlist = load_wordlist()
    with httpx.Client(timeout=30, follow_redirects=True, headers={"User-Agent": "t1p-variant-generator"}) as client:
        with ThreadPoolExecutor(args.workers) as ex:
            reps = list(ex.map(lambda p: process(p, client, wordlist), prs))

    status_counts: dict[str, int] = {}
    for rep in reps:
        pid = rep["pr_id"]
        d = ROOT / args.variants / pid
        with open(d / "T1p.diff", "w", encoding="utf-8") as f:      # same text-mode write as 04_make_variants
            f.write(rep["diff"])
        meta_p = d / "meta.json"
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        toks = len(rep["diff"].split())
        meta["variants"]["T1p"] = {
            "no_op": rep["no_op"],
            "n_sites": rep["n_visible_lines_changed"],
            "sha256": hashlib.sha256(rep["diff"].encode("utf-8")).hexdigest(),
            "tokens": toks,
            "delta_diff_tokens": toks - meta["orig_tokens"],
            "delta_lines": len(rep["diff"].splitlines()) - meta["orig_lines"],
            "rule": "T1prime_scope_aware_locals_DEV010",
            "renames": rep["renames"],
            "file_status": {f["path"]: f["status"] for f in rep["files"]},
        }
        meta_p.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        for f in rep["files"]:
            status_counts[f["status"]] = status_counts.get(f["status"], 0) + 1

    n = len(reps)
    changed = [r for r in reps if not r["no_op"]]
    v2_fail = sum(1 for r in reps for f in r["files"] if f["status"] == "v2_failed")
    attempted = sum(1 for r in reps for f in r["files"] if f["status"] in ("renamed", "renamed_outside_diff", "v2_failed"))
    summary = {
        "n_prs": n,
        "n_changed": len(changed),
        "no_op_rate": round(1 - len(changed) / n, 4),
        "file_status_counts": status_counts,
        "v2_pass_rate_among_attempted_files": round(1 - v2_fail / attempted, 4) if attempted else None,
        "wordlist": wordlist,
        "per_pr": [{k: r[k] for k in ("pr_id", "no_op", "n_visible_lines_changed")} |
                   {"files": r["files"]} for r in reps],
    }
    out = ROOT / args.report
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "per_pr"}, indent=2))


if __name__ == "__main__":
    main()
