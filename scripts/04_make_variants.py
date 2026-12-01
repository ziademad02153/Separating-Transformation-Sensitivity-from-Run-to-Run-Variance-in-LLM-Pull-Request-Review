"""
04_make_variants.py — Generate Semantics-Preserving Variants & Controls
Reads input manifest (e.g. pilot_prs.jsonl or selected_prs.jsonl) and generates:
- T0 (identity)
- T1 (local identifier renaming)
- T2 (type hint injection)
- T3 (comment stripping)
- T4 (black formatting)
- N (negative fault mutation)
Saves variants to data/variants/<pr_id>/ with meta.json.
"""

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.transforms.t0_identity import apply_t0
from src.transforms.t1_rename import apply_t1_to_diff
from src.transforms.t2_hints import apply_t2_to_diff
from src.transforms.t3_comments import apply_t3_to_diff
from src.transforms.t4_format import apply_t4_to_diff
from src.transforms.n_mutate import apply_n_to_diff

def calculate_token_count(text: str) -> int:
    return len(text.split())

def process_pr(pr_record: dict, output_base: Path):
    pr_id = pr_record["instance_id"]
    orig_diff = pr_record["diff"]
    pr_dir = output_base / pr_id
    pr_dir.mkdir(parents=True, exist_ok=True)

    # 1. Save original diff
    orig_path = pr_dir / "orig.diff"
    with open(orig_path, "w", encoding="utf-8") as f:
        f.write(orig_diff)

    orig_tokens = calculate_token_count(orig_diff)
    orig_hash = hashlib.sha256(orig_diff.encode("utf-8")).hexdigest()

    meta = {
        "pr_id": pr_id,
        "repo": pr_record["repo"],
        "orig_sha256": orig_hash,
        "orig_tokens": orig_tokens,
        "orig_lines": len(orig_diff.splitlines()),
        "variants": {}
    }

    # Transform dispatcher
    transforms = {
        "T0": lambda d: apply_t0(d),
        "T1": lambda d: apply_t1_to_diff(d),
        "T2": lambda d: apply_t2_to_diff(d),
        "T3": lambda d: apply_t3_to_diff(d),
        "T4": lambda d: apply_t4_to_diff(d),
        "N": lambda d: apply_n_to_diff(d, seed=42)
    }

    for cond, func in transforms.items():
        res = func(orig_diff)
        variant_diff = res["transformed_diff"]
        
        # Save diff file
        var_path = pr_dir / f"{cond}.diff"
        with open(var_path, "w", encoding="utf-8") as f:
            f.write(variant_diff)

        var_tokens = calculate_token_count(variant_diff)
        var_hash = hashlib.sha256(variant_diff.encode("utf-8")).hexdigest()

        meta["variants"][cond] = {
            "no_op": res.get("no_op", False),
            "n_sites": res.get("n_sites", 0),
            "sha256": var_hash,
            "tokens": var_tokens,
            "delta_diff_tokens": var_tokens - orig_tokens,
            "delta_lines": len(variant_diff.splitlines()) - meta["orig_lines"],
            "rule": res.get("rule", cond)
        }
        if "original_target" in res:
            meta["variants"][cond]["original_target"] = res["original_target"]
            meta["variants"][cond]["replacement"] = res["replacement"]
        if "mutation_description" in res:
            meta["variants"][cond]["mutation_description"] = res["mutation_description"]

    # Save meta.json
    with open(pr_dir / "meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    return meta

def main():
    parser = argparse.ArgumentParser(description="Generate PR transformation variants")
    parser.add_argument("--manifest", type=str, default="data/manifest/pilot_prs.jsonl", help="Input manifest jsonl")
    parser.add_argument("--output_dir", type=str, default="data/variants", help="Variants root directory")
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    output_dir = Path(args.output_dir)

    if not manifest_path.exists():
        print(f"Error: Manifest not found: {manifest_path}")
        sys.exit(1)

    print(f"Processing PRs from {manifest_path} into {output_dir}...")
    records = []
    with open(manifest_path, "r", encoding="utf-8") as f:
        for line in f:
            records.append(json.loads(line))

    success_count = 0
    for r in records:
        process_pr(r, output_dir)
        success_count += 1

    print(f"Successfully generated variants for {success_count} PRs in {output_dir}")

if __name__ == "__main__":
    main()
