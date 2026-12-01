"""
07_run_jobs.py — Sequential Job Execution Engine with Atomic Resume
Implements PLAN.md Section 8.8, 9.3, 9.4, 9.5:
- Sequential execution per model block (OLLAMA_NUM_PARALLEL=1)
- Model warm-up and explicit unloading (keep_alive=0) between blocks
- Atomic writing: writes to .tmp then renames to <job_id>.json
- Resume capability: skips completed valid jobs
- One-time retry on parse failure (Section 8.7 Rule 5)
- Full metrics logging
"""

import argparse
import datetime
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from tqdm import tqdm

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.ollama_client import OllamaClient
from src.prompts import build_review_prompt

def sanitize_model_name(model_name: str) -> str:
    return model_name.replace(":", "_").replace("/", "__")

def load_positive_controls(pos_manifest_path: Path) -> dict:
    pos_map = {}
    if pos_manifest_path.exists():
        with open(pos_manifest_path, "r", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                pos_map[r["instance_id"]] = r["diff"]
    return pos_map

def get_job_diff(job: dict, variants_root: Path, pos_map: dict) -> tuple[str, str]:
    """Retrieves diff text and diff SHA-256 for a job."""
    pid = job["pr_id"]
    cond = job["condition"]
    is_pos = job.get("is_positive_control", False)

    if is_pos:
        diff_text = pos_map.get(pid, "")
        if not diff_text:
            raise FileNotFoundError(f"Positive control diff not found for {pid}")
    else:
        diff_file = variants_root / pid / f"{cond}.diff"
        if not diff_file.exists():
            raise FileNotFoundError(f"Variant diff not found: {diff_file}")
        with open(diff_file, "r", encoding="utf-8") as f:
            diff_text = f.read()

    diff_sha256 = hashlib.sha256(diff_text.encode("utf-8")).hexdigest()
    return diff_text, diff_sha256

def execute_job(
    client: OllamaClient,
    job: dict,
    diff_text: str,
    diff_sha256: str,
    output_path: Path,
    num_ctx: int = 8192
) -> dict:
    """Executes a single job, applying Section 8.7 retry rule if needed."""
    model = job["model"]
    tau = float(job["temperature"])
    seed = int(job["seed"])
    prompt_var = job.get("prompt_variant", "p1")

    # Build prompt
    sys_prompt, user_prompt, prompt_sha256 = build_review_prompt(diff_text, prompt_var)

    # Options per PLAN.md Section 8.6
    options = {
        "temperature": tau,
        "seed": seed,
        "num_ctx": num_ctx,
        "num_predict": 8192 if "nemotron" in model else (4096 if "gpt-oss" in model else 2048),
        "repeat_penalty": 1.0
    }
    if tau == 0.0:
        options["top_p"] = 1.0
        options["top_k"] = 1
    else:
        options["top_p"] = 0.95
        options["top_k"] = 40

    ts_start = datetime.datetime.now(datetime.timezone.utc).isoformat()
    res = client.chat_review(model, sys_prompt, user_prompt, options)

    # Robust Network Retry: If network drops, pause and wait until reconnected
    while res["done_reason"] == "network_error":
        time.sleep(10.0)
        res = client.chat_review(model, sys_prompt, user_prompt, options)

    # Section 8.7 Rule 5: Retry once on parse failure with exact same params
    if not res["parse_ok"] and res["done_reason"] != "network_error":
        time.sleep(1.0)
        retry_res = client.chat_review(model, sys_prompt, user_prompt, options)
        if retry_res["parse_ok"]:
            res = retry_res

    # Build record (Section 8.8)
    record = {
        "job_id": job["job_id"],
        "ts_utc": ts_start,
        "model": model,
        "pr_id": job["pr_id"],
        "repo": job["repo"],
        "condition": job["condition"],
        "temperature": tau,
        "seed": seed,
        "rep": job.get("rep", 0),
        "prompt_variant": prompt_var,
        "prompt_sha256": prompt_sha256,
        "diff_sha256": diff_sha256,
        "options": options,
        "content_raw": res["content_raw"],
        "thinking_raw": res["thinking_raw"],
        "parsed": res["parsed"],
        "parse_ok": res["parse_ok"],
        "parse_error": res["parse_error"],
        "inconsistent": res["inconsistent"],
        "done_reason": res["done_reason"],
        "prompt_eval_count": res["prompt_eval_count"],
        "eval_count": res["eval_count"],
        "total_duration_ns": res["total_duration_ns"],
        "load_duration_ns": res["load_duration_ns"],
        "eval_duration_ns": res["eval_duration_ns"],
        "http_attempts": res["http_attempts"]
    }

    # Atomic write: write to .tmp then rename
    tmp_path = output_path.with_suffix(".json.tmp")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(record, f, indent=2)
    os.replace(tmp_path, output_path)

    return record

def run_all_jobs(jobs_file: Path, runs_dir: Path, variants_dir: Path, pos_manifest: Path, limit: int = None, models_filter: list[str] = None):
    print(f"Reading jobs from {jobs_file}...")
    jobs = []
    with open(jobs_file, "r", encoding="utf-8") as f:
        for line in f:
            j = json.loads(line)
            if models_filter and j["model"] not in models_filter:
                continue
            jobs.append(j)

    if limit:
        jobs = jobs[:limit]

    print(f"Total jobs to process: {len(jobs)}")
    pos_map = load_positive_controls(pos_manifest)

    # Group jobs by model (Section 9.3)
    model_groups = {}
    for j in jobs:
        m = j["model"]
        if m not in model_groups:
            model_groups[m] = []
        model_groups[m].append(j)

    client = OllamaClient(timeout_s=180.0, max_retries=2)

    total_completed = 0
    total_skipped = 0
    total_parse_errors = 0

    for model_name, model_jobs in model_groups.items():
        clean_model = sanitize_model_name(model_name)
        model_out_dir = runs_dir / clean_model
        model_out_dir.mkdir(parents=True, exist_ok=True)

        print(f"\n=======================================================")
        print(f"Starting Model Block: {model_name} ({len(model_jobs)} jobs)")
        print(f"=======================================================")

        # Warm-up call (Section 9.3)
        print(f"Warming up {model_name} in VRAM...")
        w_ok = client.warmup_model(model_name)
        print(f"Warm-up status: {'SUCCESS' if w_ok else 'FAILED/TIMED OUT'}")

        pbar = tqdm(model_jobs, desc=f"Running {clean_model}", unit="job")
        for job in pbar:
            jid = job["job_id"]
            out_file = model_out_dir / f"{jid}.json"

            # Resume check: skip if output file already exists and is valid
            if out_file.exists():
                try:
                    with open(out_file, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if data.get("done_reason") != "network_error" and "parse_ok" in data:
                        total_skipped += 1
                        continue
                except Exception:
                    pass

            try:
                diff_text, diff_sha256 = get_job_diff(job, variants_dir, pos_map)
                rec = execute_job(client, job, diff_text, diff_sha256, out_file, num_ctx=8192)
                total_completed += 1
                if not rec["parse_ok"]:
                    total_parse_errors += 1
                
                # Update progress bar description with stats
                verdict_str = rec["parsed"]["verdict"] if rec["parsed"] else "ERR"
                pbar.set_postfix({"done": total_completed, "verdict": verdict_str, "errs": total_parse_errors})
            except Exception as e:
                print(f"\n[ERROR] Job {jid} failed with exception: {e}")

        # Unload model between blocks (Section 9.3)
        print(f"\nUnloading {model_name} from VRAM (keep_alive=0)...")
        client.unload_model(model_name)
        time.sleep(3.0)

    print("\n=======================================================")
    print(f"Execution Complete!")
    print(f"  - Newly Completed: {total_completed}")
    print(f"  - Skipped (Resumed): {total_skipped}")
    print(f"  - Parse Errors: {total_parse_errors}")
    print(f"=======================================================")

def main():
    parser = argparse.ArgumentParser(description="Execute experiment jobs against Ollama")
    parser.add_argument("--jobs", type=str, default="jobs/jobs_pilot.jsonl", help="Input jobs jsonl")
    parser.add_argument("--runs_dir", type=str, default="runs", help="Output runs directory")
    parser.add_argument("--variants_dir", type=str, default="data/variants", help="Variants root directory")
    parser.add_argument("--pos_manifest", type=str, default="data/manifest/positive_control_prs.jsonl", help="Positive control manifest")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of jobs (for testing)")
    parser.add_argument("--models", nargs="+", default=None, help="Explicit list of models to run")
    args = parser.parse_args()

    run_all_jobs(
        jobs_file=Path(args.jobs),
        runs_dir=Path(args.runs_dir),
        variants_dir=Path(args.variants_dir),
        pos_manifest=Path(args.pos_manifest),
        limit=args.limit,
        models_filter=args.models
    )

if __name__ == "__main__":
    main()
