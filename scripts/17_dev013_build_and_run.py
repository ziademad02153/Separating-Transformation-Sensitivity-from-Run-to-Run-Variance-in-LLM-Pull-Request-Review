"""
17_dev013_build_and_run.py -- DEV-013 sensitivity batch (removes the batch confound of the T1' comparison).

Qwen3-Coder, tau=0.7, prompt P1, seeds 101-105, the 146 PRs where T1' is applied: 5 original runs and 5 T1' runs
per PR, issued in ONE randomly ordered batch (fixed shuffle seed 13). Results go to runs_dev013/ (never to runs/), so the
primary analysis files are untouched. Every record also stores the Ollama version and the model digest reported by the
server at the time of the call.

  python scripts/17_dev013_build_and_run.py --build     # writes jobs/jobs_dev013.jsonl
  python scripts/17_dev013_build_and_run.py --run       # executes (resumable)
"""
import argparse
import json
import os
import random
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

MODEL = "qwen3-coder:latest"
JOBS = ROOT / "jobs" / "jobs_dev013.jsonl"
OUT = ROOT / "runs_dev013" / "qwen3-coder_latest"


def build():
    sel = [json.loads(l) for l in open(ROOT / "data/manifest/selected_prs.jsonl", encoding="utf-8")]
    jobs = []
    for pr in sel:
        meta = json.load(open(ROOT / "data/variants" / pr["instance_id"] / "meta.json", encoding="utf-8"))
        if meta["variants"]["T1p"]["no_op"]:
            continue
        for cond in ("orig", "T1p"):
            for seed in range(101, 106):
                jobs.append({"job_id": f"qwen3-coder_latest__{pr['instance_id']}__{cond}__t0.7__s{seed}__r0__dev013",
                             "model": MODEL, "pr_id": pr["instance_id"], "repo": pr["repo"], "condition": cond,
                             "temperature": 0.7, "seed": seed, "rep": 0, "prompt_variant": "p1",
                             "is_pilot": False, "is_positive_control": False})
    random.Random(13).shuffle(jobs)
    with open(JOBS, "w", encoding="utf-8") as f:
        for j in jobs:
            f.write(json.dumps(j) + "\n")
    print(f"{len(jobs)} jobs ({len({j['pr_id'] for j in jobs})} PRs) -> {JOBS}")


def server_info(base):
    ver = httpx.get(f"{base}/api/version", timeout=30).json().get("version")
    tags = httpx.get(f"{base}/api/tags", timeout=30).json()["models"]
    dig = next((m["digest"] for m in tags if m["name"] == MODEL), None)
    return ver, dig


def run():
    import importlib.util
    spec = importlib.util.spec_from_file_location("run_jobs", ROOT / "scripts" / "07_run_jobs.py")
    rj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rj)
    from src.ollama_client import OllamaClient
    client = OllamaClient(timeout_s=180.0, max_retries=2)
    base = client.base_url
    jobs = [json.loads(l) for l in open(JOBS, encoding="utf-8")]
    OUT.mkdir(parents=True, exist_ok=True)
    print("server", base, server_info(base), "jobs", len(jobs), flush=True)
    print("warmup", client.warmup_model(MODEL), flush=True)
    done = 0
    t0 = time.time()
    for j in jobs:
        f = OUT / f"{j['job_id']}.json"
        if f.exists():
            try:
                d = json.load(open(f, encoding="utf-8"))
                if d.get("done_reason") != "network_error" and "parse_ok" in d:
                    continue
            except Exception:
                pass
        ver, dig = server_info(base)
        diff_text, sha = rj.get_job_diff(j, ROOT / "data" / "variants", {})
        rec = rj.execute_job(client, j, diff_text, sha, f, num_ctx=8192)
        rec["ollama_version"], rec["model_digest"] = ver, dig
        with open(f.with_suffix(".json.tmp"), "w", encoding="utf-8") as fh:
            json.dump(rec, fh, indent=2)
        os.replace(f.with_suffix(".json.tmp"), f)
        done += 1
        if done % 25 == 0:
            print(f"{done} new, {time.time()-t0:.0f}s, last parse_ok={rec['parse_ok']}", flush=True)
    print("finished, new calls:", done, flush=True)
    client.unload_model(MODEL)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--run", action="store_true")
    a = ap.parse_args()
    if a.build:
        build()
    if a.run:
        run()
