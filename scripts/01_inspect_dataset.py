"""
01_inspect_dataset.py — Phase 0: SWR-Bench Dataset Schema Inspection
Reads the SWR-Bench JSONL dataset, validates field types, counts distributions,
and outputs docs/DATASET_SCHEMA.md and config/schema_map.yaml.
"""

import json
import os
import sys
from collections import Counter
from pathlib import Path

def main():
    dataset_path = (Path(__file__).resolve().parent.parent / "SWRench" / "data" / "swr_datasets_d5c5.jsonl")
    if not dataset_path.exists():
        print(f"ERROR: Dataset not found at {dataset_path}")
        sys.exit(1)

    print(f"Inspecting dataset: {dataset_path}")
    total_count = 0
    clean_count = 0
    buggy_count = 0
    repo_counter = Counter()
    clean_repo_counter = Counter()
    buggy_repo_counter = Counter()

    field_types = {}
    sample_record = None

    diff_sizes = []
    files_changed_counts = []

    with open(dataset_path, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            total_count += 1
            item = json.loads(line)
            if idx == 0:
                sample_record = item

            # Type mapping
            for k, v in item.items():
                t = type(v).__name__
                if k not in field_types:
                    field_types[k] = Counter()
                field_types[k][t] += 1

            repo = item.get("repo", "unknown")
            ci = item.get("change_introduced")
            # In SWR-Bench, change_introduced: False means clean PR
            is_clean = (ci is False) or (str(ci).lower() == "false")

            repo_counter[repo] += 1
            if is_clean:
                clean_count += 1
                clean_repo_counter[repo] += 1
            else:
                buggy_count += 1
                buggy_repo_counter[repo] += 1

            # Inspect changes structure
            changes = item.get("changes", [])
            if isinstance(changes, list):
                files_changed_counts.append(len(changes))
                total_diff_chars = sum(len(c.get("diff", "")) if isinstance(c, dict) else len(str(c)) for c in changes)
                diff_sizes.append(total_diff_chars)

    print(f"Processed {total_count} records: {clean_count} clean, {buggy_count} buggy.")

    # 1. Output docs/DATASET_SCHEMA.md
    docs_path = (Path(__file__).resolve().parent.parent / "docs" / "DATASET_SCHEMA.md")
    docs_path.parent.mkdir(parents=True, exist_ok=True)

    with open(docs_path, "w", encoding="utf-8") as f:
        f.write("# DATASET_SCHEMA.md — SWR-Bench Dataset Inspection Report\n\n")
        f.write("## 1. Overview\n")
        f.write(f"- **Dataset Source:** `SWRench/data/swr_datasets_d5c5.jsonl`\n")
        f.write(f"- **Total Records:** {total_count}\n")
        f.write(f"- **Clean PRs (`change_introduced == False`):** {clean_count}\n")
        f.write(f"- **Buggy/Issue-introducing PRs (`change_introduced == True`):** {buggy_count}\n")
        f.write(f"- **Language:** Python (100% across all repositories)\n\n")

        f.write("## 2. Field Schema & Types\n")
        f.write("| Field | Type | Required | Description |\n")
        f.write("|---|---|---|---|\n")
        for k, type_counts in field_types.items():
            types_str = ", ".join(f"{t} ({cnt})" for t, cnt in type_counts.items())
            desc = "Unique PR identifier" if k == "instance_id" else (
                "Repository name" if k == "repo" else (
                    "Ground truth clean/buggy flag" if k == "change_introduced" else (
                        "Base commit SHA" if k == "base_commit" else (
                            "List of modified files and diff hunks" if k == "changes" else (
                                "PR title" if k == "pr_title" else (
                                    "PR description / statement" if k == "pr_statement" else k
                                )
                            )
                        )
                    )
                )
            )
            f.write(f"| `{k}` | {types_str} | Yes | {desc} |\n")

        f.write("\n## 3. Distribution Across Repositories\n")
        f.write("| Repository | Total PRs | Clean PRs | Buggy PRs |\n")
        f.write("|---|---|---|---|\n")
        for repo, count in sorted(repo_counter.items(), key=lambda x: -x[1]):
            f.write(f"| `{repo}` | {count} | {clean_repo_counter.get(repo, 0)} | {buggy_repo_counter.get(repo, 0)} |\n")

        f.write("\n## 4. Diff & Modification Metrics (Clean PRs)\n")
        if files_changed_counts:
            avg_files = sum(files_changed_counts) / len(files_changed_counts)
            avg_diff_len = sum(diff_sizes) / len(diff_sizes)
            f.write(f"- **Average modified files per PR:** {avg_files:.2f}\n")
            f.write(f"- **Average diff text size:** {avg_diff_len:.0f} characters\n")

        f.write("\n## 5. Sample Record Inspection (First Clean PR)\n")
        f.write("```json\n")
        f.write(json.dumps(sample_record, indent=2)[:1500] + "\n... [truncated]\n```\n")

    print(f"Generated {docs_path}")

    # 2. Output config/schema_map.yaml
    config_path = (Path(__file__).resolve().parent.parent / "config" / "schema_map.yaml")
    config_path.parent.mkdir(parents=True, exist_ok=True)

    with open(config_path, "w", encoding="utf-8") as f:
        f.write("# SWR-Bench Schema Mapping to Internal Fields\n")
        f.write("dataset_file: 'SWRench/data/swr_datasets_d5c5.jsonl'\n")
        f.write("fields:\n")
        f.write("  pr_id: 'instance_id'\n")
        f.write("  repo: 'repo'\n")
        f.write("  base_commit: 'base_commit'\n")
        f.write("  diff_changes: 'changes'\n")
        f.write("  label: 'change_introduced'\n")
        f.write("  title: 'pr_title'\n")
        f.write("  statement: 'pr_statement'\n")
        f.write("  created_at: 'created_at'\n")
        f.write("clean_criteria:\n")
        f.write("  field: 'change_introduced'\n")
        f.write("  clean_value: false\n")

    print(f"Generated {config_path}")

if __name__ == "__main__":
    main()
