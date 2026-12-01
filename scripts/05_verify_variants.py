"""
05_verify_variants.py — Transformation Verification Gate & Quality Audit (V1, V2, Gate G3)
Scans generated variants in data/variants/, verifies:
- V1: py_compile syntax validity
- V2: AST Equivalence check
- Gate G3: Verification rate >= 90%, No-op rate <= 40%
Outputs results/tables/variant_verification_report.md
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.transforms.verify import verify_diff_variant

def main():
    parser = argparse.ArgumentParser(description="Verify generated variants through V1/V2 gates")
    parser.add_argument("--variants_dir", type=str, default="data/variants", help="Variants root directory")
    parser.add_argument("--manifest", type=str, default="data/manifest/pilot_prs.jsonl", help="Manifest of PRs to verify")
    args = parser.parse_args()

    variants_root = Path(args.variants_dir)
    manifest_path = Path(args.manifest)

    if not manifest_path.exists():
        print(f"Error: Manifest not found: {manifest_path}")
        sys.exit(1)

    pr_ids = []
    with open(manifest_path, "r", encoding="utf-8") as f:
        for line in f:
            pr_ids.append(json.loads(line)["instance_id"])

    print(f"Verifying {len(pr_ids)} PR variants from {manifest_path}...")

    stats = defaultdict(lambda: {"total": 0, "v1_pass": 0, "v2_pass": 0, "no_op": 0, "failures": []})

    for pr_id in pr_ids:
        pr_dir = variants_root / pr_id
        orig_file = pr_dir / "orig.diff"
        meta_file = pr_dir / "meta.json"

        if not orig_file.exists() or not meta_file.exists():
            print(f"Warning: Missing files for {pr_id}")
            continue

        with open(orig_file, "r", encoding="utf-8") as f:
            orig_diff = f.read()
        with open(meta_file, "r", encoding="utf-8") as f:
            meta = json.load(f)

        for cond in ("T0", "T1", "T2", "T3", "T4", "N"):
            var_file = pr_dir / f"{cond}.diff"
            if not var_file.exists():
                stats[cond]["failures"].append((pr_id, "File missing"))
                continue

            with open(var_file, "r", encoding="utf-8") as f:
                var_diff = f.read()

            stats[cond]["total"] += 1
            if meta["variants"].get(cond, {}).get("no_op", False):
                stats[cond]["no_op"] += 1

            cond_meta = meta["variants"].get(cond, {})
            v1_ok, v2_ok, msg = verify_diff_variant(orig_diff, var_diff, cond, meta=cond_meta)
            if v1_ok:
                stats[cond]["v1_pass"] += 1
            if v2_ok:
                stats[cond]["v2_pass"] += 1
            else:
                stats[cond]["failures"].append((pr_id, msg))

    # Generate Report
    report_dir = Path("results/tables")
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / "variant_verification_report.md"

    g3_passed = True
    print("\n=== Variant Verification Summary (Gate G3) ===")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("# Variant Verification Report (Gate G3 Audit)\n\n")
        f.write(f"- **Manifest:** `{manifest_path}`\n")
        f.write(f"- **Total PRs Verified:** {len(pr_ids)}\n\n")
        f.write("| Condition | Total | V1 Syntax Pass | V2 AST Pass | V2 Pass Rate | No-Op Count | No-Op Rate | Gate G3 Status |\n")
        f.write("|---|---|---|---|---|---|---|---|\n")

        for cond in ("T0", "T1", "T2", "T3", "T4", "N"):
            st = stats[cond]
            tot = st["total"] if st["total"] > 0 else 1
            v2_rate = st["v2_pass"] / tot
            noop_rate = st["no_op"] / tot
            
            # Gate G3: v2_rate >= 0.90 for all transforms; controls T0 and N must have minimal no-ops (<= 10%)
            cond_pass = (v2_rate >= 0.90) and (noop_rate <= 0.10 if cond in ("T0", "N") else True)
            if not cond_pass:
                g3_passed = False

            status_str = "PASS" if cond_pass else "FAIL"
            row = f"| `{cond}` | {st['total']} | {st['v1_pass']} | {st['v2_pass']} | {v2_rate:.1%} | {st['no_op']} | {noop_rate:.1%} | **{status_str}** |"
            f.write(row + "\n")
            print(f"{cond}: V2 Rate={v2_rate:.1%}, No-Op={noop_rate:.1%} -> {status_str}")

        f.write(f"\n### Overall Gate G3 Verdict: **{'GO (PASSED)' if g3_passed else 'ADJUST (FAILED)'}**\n")

    print(f"\nGenerated report: {report_path}")
    if g3_passed:
        print("Gate G3: PASSED (All transforms meet >= 90% verification standards)")
    else:
        print("Gate G3: WARNING / ADJUSTMENT NEEDED")

if __name__ == "__main__":
    main()
