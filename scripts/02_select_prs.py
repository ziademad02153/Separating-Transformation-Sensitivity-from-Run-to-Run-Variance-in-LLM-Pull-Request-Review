"""
02_select_prs.py — Phase 0: Sample Selection & Eligibility Filtering
Applies Section 6.3 eligibility criteria to SWR-Bench clean PRs:
1. label == clean (change_introduced is False)
2. All modified files end with .py (pure Python PRs)
3. Total modified patch lines between 10 and 400 (yields >= 230 pool for 30 Pilot + 200 Full Run)
4. <= 8 files modified
5. Diff length within prompt bounds
6. Disjoint stratified selection: 30 Pilot PRs + 200 Full-Run PRs (Seed: 42)
7. 50 Positive Control (change_introduced == True) PRs.
Outputs:
- data/manifest/pilot_prs.jsonl
- data/manifest/selected_prs.jsonl
- data/manifest/positive_control_prs.jsonl
- data/manifest/SELECTION_REPORT.md
"""

import json
import random
from collections import defaultdict, Counter
from pathlib import Path

def parse_patch_lines(patch_text):
    return len(patch_text.splitlines())

def evaluate_pr(item, min_lines=10, max_lines=400):
    commits = item.get("pr_commits", [])
    if not commits:
        return False, "No commits found", 0, 0, ""

    files_modified = set()
    total_lines = 0
    full_diff_parts = []

    for c in commits:
        diffs = c.get("diff", [])
        for d in diffs:
            fname = d.get("file", "")
            patch = d.get("patch", "")
            if not fname:
                continue
            
            # Rule 2: Pure Python only
            if not fname.endswith(".py"):
                return False, f"Non-python file modified: {fname}", 0, 0, ""

            files_modified.add(fname)
            lines = parse_patch_lines(patch)
            total_lines += lines
            full_diff_parts.append(f"--- a/{fname}\n+++ b/{fname}\n{patch}")

    # Rule 4: <= 8 files modified
    if len(files_modified) > 8:
        return False, f"Too many files modified ({len(files_modified)} > 8)", len(files_modified), total_lines, ""
    
    if len(files_modified) == 0:
        return False, "No files modified", 0, 0, ""

    # Rule 3: Modified lines between 10 and 400
    if total_lines < min_lines:
        return False, f"Too few lines modified ({total_lines} < {min_lines})", len(files_modified), total_lines, ""
    if total_lines > max_lines:
        return False, f"Too many lines modified ({total_lines} > {max_lines})", len(files_modified), total_lines, ""

    unified_diff = "\n\n".join(full_diff_parts)

    # Rule 5: Length heuristic (characters < 40000 approx 10k tokens)
    if len(unified_diff) > 40000:
        return False, f"Diff character length exceeds threshold ({len(unified_diff)})", len(files_modified), total_lines, ""

    return True, "Eligible", len(files_modified), total_lines, unified_diff

def main():
    dataset_path = (Path(__file__).resolve().parent.parent / "SWRench" / "data" / "swr_datasets_d5c5.jsonl")
    manifest_dir = (Path(__file__).resolve().parent.parent / "data" / "manifest")
    manifest_dir.mkdir(parents=True, exist_ok=True)

    clean_eligible = []
    clean_ineligible_reasons = defaultdict(int)
    buggy_candidates = []

    with open(dataset_path, "r", encoding="utf-8") as f:
        for line in f:
            item = json.loads(line)
            ci = item.get("change_introduced")
            is_clean = (ci is False) or (str(ci).lower() == "false")
            
            is_ok, reason, n_files, n_lines, u_diff = evaluate_pr(item, min_lines=10, max_lines=400)

            record = {
                "instance_id": item["instance_id"],
                "repo": item["repo"],
                "base_commit": item["base_commit"],
                "title": item.get("pr_title", ""),
                "n_files": n_files,
                "n_lines": n_lines,
                "diff": u_diff
            }

            if is_clean:
                if is_ok:
                    clean_eligible.append(record)
                else:
                    clean_ineligible_reasons[reason] += 1
            else:
                if is_ok:
                    buggy_candidates.append(record)

    print(f"Total Clean PRs in SWR-Bench: 500")
    print(f"Eligible Clean PRs (Pure-Python, 10-400 lines, <=8 files): {len(clean_eligible)}")

    # Deterministic seed
    random.seed(42)

    # Stratified split across repositories
    repo_to_prs = defaultdict(list)
    for pr in clean_eligible:
        repo_to_prs[pr["repo"]].append(pr)

    for r in repo_to_prs:
        random.shuffle(repo_to_prs[r])

    pilot_prs = []
    selected_prs = []

    total_eligible = len(clean_eligible)
    target_pilot = 30
    target_full = 200

    assert total_eligible >= (target_pilot + target_full), f"Insufficient pool: {total_eligible} < {target_pilot + target_full}"

    # Allocate pilot (proportional stratified)
    for repo, prs in sorted(repo_to_prs.items()):
        quota = max(1, round(len(prs) * target_pilot / total_eligible))
        take = min(quota, len(prs))
        pilot_prs.extend(prs[:take])
        prs[:] = prs[take:]

    # Trim to exactly 30
    random.shuffle(pilot_prs)
    if len(pilot_prs) > target_pilot:
        excess = pilot_prs[target_pilot:]
        pilot_prs = pilot_prs[:target_pilot]
        for p in excess:
            repo_to_prs[p["repo"]].append(p)

    # Allocate full run (200) from remaining
    remaining = [p for prs in repo_to_prs.values() for p in prs]
    random.shuffle(remaining)
    selected_prs = remaining[:target_full]

    # Positive control: 50 buggy PRs
    random.shuffle(buggy_candidates)
    positive_control_prs = buggy_candidates[:50]

    def save_jsonl(path, records):
        with open(path, "w", encoding="utf-8") as f:
            for r in records:
                f.write(json.dumps(r) + "\n")
        print(f"Saved {len(records)} records to {path}")

    save_jsonl(manifest_dir / "pilot_prs.jsonl", pilot_prs)
    save_jsonl(manifest_dir / "selected_prs.jsonl", selected_prs)
    save_jsonl(manifest_dir / "positive_control_prs.jsonl", positive_control_prs)

    # Verify disjointness
    pilot_ids = set(p["instance_id"] for p in pilot_prs)
    selected_ids = set(p["instance_id"] for p in selected_prs)
    overlap = pilot_ids.intersection(selected_ids)
    assert len(overlap) == 0, f"FATAL: Overlap detected between Pilot and Selected: {overlap}"
    print(f"Disjointness verified: 0 overlapping instances between Pilot ({len(pilot_ids)}) and Selected ({len(selected_ids)}).")

    # Generate Report
    report_path = manifest_dir / "SELECTION_REPORT.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("# SELECTION_REPORT.md — SWR-Bench PR Sample Selection\n\n")
        f.write(f"- **Random Seed:** 42\n")
        f.write(f"- **Total Clean PRs Evaluated:** 500\n")
        f.write(f"- **Eligible Clean PRs Pool:** {total_eligible}\n")
        f.write(f"- **Pilot Disjoint Sample ($N={len(pilot_prs)}$):** 30 PRs\n")
        f.write(f"- **Full-Run Disjoint Sample ($N={len(selected_prs)}$):** 200 PRs\n")
        f.write(f"- **Positive Control Sample ($N={len(positive_control_prs)}$):** 50 PRs\n")
        f.write(f"- **Disjointness Check:** PASSED (Overlap = 0)\n\n")
        f.write("## Pilot Sample by Repository\n")
        pilot_counts = Counter(p["repo"] for p in pilot_prs)
        for r, c in sorted(pilot_counts.items(), key=lambda x: -x[1]):
            f.write(f"- `{r}`: {c}\n")
        f.write("\n## Full-Run Sample by Repository\n")
        full_counts = Counter(p["repo"] for p in selected_prs)
        for r, c in sorted(full_counts.items(), key=lambda x: -x[1]):
            f.write(f"- `{r}`: {c}\n")

    print(f"Generated {report_path}")

if __name__ == "__main__":
    main()
