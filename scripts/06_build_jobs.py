"""
06_build_jobs.py — Build Deterministic Job Manifests (Pilot & Full)
Implements PLAN.md Section 9 and Section 11:
- Builds jobs/jobs_pilot.jsonl for the 30-PR pilot study
- Builds jobs/jobs_full.jsonl for the 200-PR full pre-registered experiment
- Shuffles within model blocks using a fixed seed (Section 9.3)
"""

import argparse
import hashlib
import json
import random
import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent))

def sanitize_model_name(model_name: str) -> str:
    return model_name.replace(":", "_").replace("/", "__")

def build_pilot_jobs(pilot_manifest: Path, positive_manifest: Path, output_file: Path, seed: int = 42):
    print(f"Building pilot jobs from {pilot_manifest}...")
    
    with open(pilot_manifest, "r", encoding="utf-8") as f:
        pilot_prs = [json.loads(line) for line in f]

    pos_prs = []
    if positive_manifest.exists():
        with open(positive_manifest, "r", encoding="utf-8") as f:
            pos_prs = [json.loads(line) for line in f][:30]

    jobs = []

    # Model 1: qwen3-coder:latest (Comprehensive pilot protocol)
    m1 = "qwen3-coder:latest"
    m1_jobs = []

    # 1. Main-T0: 30 PRs x (orig, T0, T1, T2, T3, T4) @ tau=0, seed=101
    for pr in pilot_prs:
        pid = pr["instance_id"]
        repo = pr["repo"]
        for cond in ("orig", "T0", "T1", "T2", "T3", "T4"):
            jid = f"{sanitize_model_name(m1)}__{pid}__{cond}__t0.0__s101__r0"
            m1_jobs.append({
                "job_id": jid,
                "model": m1,
                "pr_id": pid,
                "repo": repo,
                "condition": cond,
                "temperature": 0.0,
                "seed": 101,
                "rep": 0,
                "prompt_variant": "p1",
                "is_pilot": True,
                "is_positive_control": False
            })

        # 2. Negative control: 30 PRs x N @ tau=0, seed=101
        jid_n = f"{sanitize_model_name(m1)}__{pid}__N__t0.0__s101__r0"
        m1_jobs.append({
            "job_id": jid_n,
            "model": m1,
            "pr_id": pid,
            "repo": repo,
            "condition": "N",
            "temperature": 0.0,
            "seed": 101,
            "rep": 0,
            "prompt_variant": "p1",
            "is_pilot": True,
            "is_positive_control": False
        })

        # 3. Determinism test (Gate G2): 30 PRs x orig @ tau=0, seed=101, 2 extra runs
        for rep in (1, 2):
            jid_det = f"{sanitize_model_name(m1)}__{pid}__orig__t0.0__s101__r{rep}"
            m1_jobs.append({
                "job_id": jid_det,
                "model": m1,
                "pr_id": pid,
                "repo": repo,
                "condition": "orig",
                "temperature": 0.0,
                "seed": 101,
                "rep": rep,
                "prompt_variant": "p1",
                "is_pilot": True,
                "is_positive_control": False
            })

        # 4. Main-T07: 30 PRs x (orig, T1) @ tau=0.7 x 3 seeds (101, 102, 103)
        for cond in ("orig", "T1"):
            for s in (101, 102, 103):
                jid_t07 = f"{sanitize_model_name(m1)}__{pid}__{cond}__t0.7__s{s}__r0"
                m1_jobs.append({
                    "job_id": jid_t07,
                    "model": m1,
                    "pr_id": pid,
                    "repo": repo,
                    "condition": cond,
                    "temperature": 0.7,
                    "seed": s,
                    "rep": 0,
                    "prompt_variant": "p1",
                    "is_pilot": True,
                    "is_positive_control": False
                })

    # 5. Positive control (Change-PRs): 30 PRs x orig @ tau=0, seed=101
    for pr in pos_prs:
        pid = pr["instance_id"]
        repo = pr["repo"]
        jid_pos = f"{sanitize_model_name(m1)}__{pid}__orig__t0.0__s101__r0__pos"
        m1_jobs.append({
            "job_id": jid_pos,
            "model": m1,
            "pr_id": pid,
            "repo": repo,
            "condition": "orig",
            "temperature": 0.0,
            "seed": 101,
            "rep": 0,
            "prompt_variant": "p1",
            "is_pilot": True,
            "is_positive_control": True
        })

    # Shuffle within Model 1
    rng = random.Random(seed)
    rng.shuffle(m1_jobs)
    jobs.extend(m1_jobs)

    # Models 2 & 3: gpt-oss:20b and nemotron-cascade-2:latest (10 PRs x orig, T0, T1, N @ tau=0)
    for m in ("gpt-oss:20b", "nemotron-cascade-2:latest"):
        m_jobs = []
        for pr in pilot_prs[:10]:
            pid = pr["instance_id"]
            repo = pr["repo"]
            for cond in ("orig", "T0", "T1", "N"):
                jid = f"{sanitize_model_name(m)}__{pid}__{cond}__t0.0__s101__r0"
                m_jobs.append({
                    "job_id": jid,
                    "model": m,
                    "pr_id": pid,
                    "repo": repo,
                    "condition": cond,
                    "temperature": 0.0,
                    "seed": 101,
                    "rep": 0,
                    "prompt_variant": "p1",
                    "is_pilot": True,
                    "is_positive_control": False
                })
        rng.shuffle(m_jobs)
        jobs.extend(m_jobs)

    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        for job in jobs:
            f.write(json.dumps(job) + "\n")

    print(f"Generated {len(jobs)} pilot jobs in {output_file}")
    print(f"  - {m1}: {len(m1_jobs)} jobs")
    print(f"  - gpt-oss:20b: 40 jobs")
    print(f"  - nemotron-cascade-2:latest: 40 jobs")
    return len(jobs)

def build_full_jobs(selected_manifest: Path, positive_manifest: Path, output_file: Path, seed: int = 42):
    print(f"Building FULL study jobs from {selected_manifest}...")
    with open(selected_manifest, "r", encoding="utf-8") as f:
        selected_prs = [json.loads(line) for line in f]

    pos_prs = []
    if positive_manifest.exists():
        with open(positive_manifest, "r", encoding="utf-8") as f:
            pos_prs = [json.loads(line) for line in f][:50]

    all_jobs = []
    models = ["qwen3-coder:latest", "gpt-oss:20b", "nemotron-cascade-2:latest"]

    for model_name in models:
        m_jobs = []
        clean_m = sanitize_model_name(model_name)

        # 1. Main-T0: 200 PRs x (orig, T1, T2, T3, T4) @ tau=0, seed=101
        for pr in selected_prs:
            pid = pr["instance_id"]
            repo = pr["repo"]
            for cond in ("orig", "T1", "T2", "T3", "T4"):
                m_jobs.append({
                    "job_id": f"{clean_m}__{pid}__{cond}__t0.0__s101__r0",
                    "model": model_name,
                    "pr_id": pid,
                    "repo": repo,
                    "condition": cond,
                    "temperature": 0.0,
                    "seed": 101,
                    "rep": 0,
                    "prompt_variant": "p1",
                    "is_pilot": False,
                    "is_positive_control": False
                })

            # 2. Negative Control: 200 PRs x N @ tau=0, seed=101
            m_jobs.append({
                "job_id": f"{clean_m}__{pid}__N__t0.0__s101__r0",
                "model": model_name,
                "pr_id": pid,
                "repo": repo,
                "condition": "N",
                "temperature": 0.0,
                "seed": 101,
                "rep": 0,
                "prompt_variant": "p1",
                "is_pilot": False,
                "is_positive_control": False
            })

            # 3. Main-T07: 200 PRs x (orig, T1, T2, T3, T4) @ tau=0.7 x 5 seeds
            for cond in ("orig", "T1", "T2", "T3", "T4"):
                for s in (101, 102, 103, 104, 105):
                    m_jobs.append({
                        "job_id": f"{clean_m}__{pid}__{cond}__t0.7__s{s}__r0",
                        "model": model_name,
                        "pr_id": pid,
                        "repo": repo,
                        "condition": cond,
                        "temperature": 0.7,
                        "seed": s,
                        "rep": 0,
                        "prompt_variant": "p1",
                        "is_pilot": False,
                        "is_positive_control": False
                    })

        # 4. Determinism check: 50 PRs x orig @ tau=0, seed=101, 2 extra runs
        for pr in selected_prs[:50]:
            pid = pr["instance_id"]
            repo = pr["repo"]
            for rep in (1, 2):
                m_jobs.append({
                    "job_id": f"{clean_m}__{pid}__orig__t0.0__s101__r{rep}",
                    "model": model_name,
                    "pr_id": pid,
                    "repo": repo,
                    "condition": "orig",
                    "temperature": 0.0,
                    "seed": 101,
                    "rep": rep,
                    "prompt_variant": "p1",
                    "is_pilot": False,
                    "is_positive_control": False
                })

        # 5. Positive control (Change-PRs): 50 PRs x orig @ tau=0, seed=101
        for pr in pos_prs:
            pid = pr["instance_id"]
            repo = pr["repo"]
            m_jobs.append({
                "job_id": f"{clean_m}__{pid}__orig__t0.0__s101__r0__pos",
                "model": model_name,
                "pr_id": pid,
                "repo": repo,
                "condition": "orig",
                "temperature": 0.0,
                "seed": 101,
                "rep": 0,
                "prompt_variant": "p1",
                "is_pilot": False,
                "is_positive_control": True
            })

        # 6. Prompt Sensitivity: 30 PRs x (orig, T1..T4) @ tau=0, seed=101, variant=p2_sensitivity
        for pr in selected_prs[:30]:
            pid = pr["instance_id"]
            repo = pr["repo"]
            for cond in ("orig", "T1", "T2", "T3", "T4"):
                m_jobs.append({
                    "job_id": f"{clean_m}__{pid}__{cond}__t0.0__s101__r0__p2",
                    "model": model_name,
                    "pr_id": pid,
                    "repo": repo,
                    "condition": cond,
                    "temperature": 0.0,
                    "seed": 101,
                    "rep": 0,
                    "prompt_variant": "p2_sensitivity",
                    "is_pilot": False,
                    "is_positive_control": False
                })

        # Shuffle within each model block
        rng = random.Random(seed)
        rng.shuffle(m_jobs)
        all_jobs.extend(m_jobs)
        print(f"  - {model_name}: {len(m_jobs)} jobs")

    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        for job in all_jobs:
            f.write(json.dumps(job) + "\n")

    print(f"Generated {len(all_jobs)} full study jobs in {output_file}")
    return len(all_jobs)

def main():
    parser = argparse.ArgumentParser(description="Build experiment job manifests")
    parser.add_argument("--mode", type=str, default="pilot", choices=["pilot", "full"], help="Build pilot or full jobs")
    parser.add_argument("--output", type=str, default=None, help="Output file")
    args = parser.parse_args()

    pilot_manifest = Path("data/manifest/pilot_prs.jsonl")
    selected_manifest = Path("data/manifest/selected_prs.jsonl")
    pos_manifest = Path("data/manifest/positive_control_prs.jsonl")

    if args.mode == "pilot":
        out = Path(args.output) if args.output else Path("jobs/jobs_pilot.jsonl")
        build_pilot_jobs(pilot_manifest, pos_manifest, out)
    else:
        out = Path(args.output) if args.output else Path("jobs/jobs_full.jsonl")
        build_full_jobs(selected_manifest, pos_manifest, out)

if __name__ == "__main__":
    main()
