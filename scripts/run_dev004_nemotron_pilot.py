"""
run_dev004_nemotron_pilot.py — Execute DEV-004 100-Job Pilot Pre-Flight Gate for nemotron-cascade-2:latest
Uses strictly disjoint pilot_prs.jsonl (100 jobs, seed=42), num_predict=8192, num_ctx=8192.
Outputs to runs_pilot_nemotron_dev004/ without touching runs/.
Reports quality metrics ONLY (NO flips).
"""

import json
import os
import random
import sys
import time
import datetime
import hashlib
import collections as C
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.ollama_client import OllamaClient
from src.prompts import build_review_prompt


def main():
    model = "nemotron-cascade-2:latest"
    pilot_prs = [json.loads(l) for l in open("data/manifest/pilot_prs.jsonl", encoding="utf-8")]
    variants_dir = Path("data/variants")
    out_dir = Path("runs_pilot_nemotron_dev004")
    out_dir.mkdir(parents=True, exist_ok=True)

    # Build candidate pool from pilot PRs across (orig, T1..T4) and tau in (0.0, 0.7)
    pool = []
    for pr in pilot_prs:
        pid = pr["instance_id"]
        for cond in ("orig", "T1", "T2", "T3", "T4"):
            v_file = variants_dir / pid / f"{cond}.diff"
            if not v_file.exists():
                continue
            for tau, seed in ((0.0, 101), (0.7, 101), (0.7, 102)):
                pool.append({
                    "job_id": f"nemotron_dev004__{pid}__{cond}__t{tau}__s{seed}",
                    "pr_id": pid,
                    "repo": pr["repo"],
                    "condition": cond,
                    "temperature": tau,
                    "seed": seed,
                    "diff_path": str(v_file),
                })

    rng = random.Random(42)
    rng.shuffle(pool)
    selected = pool[:100]

    client = OllamaClient(timeout_s=240.0, max_retries=2)
    print("Unloading gpt-oss:20b and warming up nemotron-cascade-2:latest...", flush=True)
    client.unload_model("gpt-oss:20b")
    w_ok = client.warmup_model(model)
    print(f"Warmup status: {'SUCCESS' if w_ok else 'FAILED'}", flush=True)

    records = []
    for i, job in enumerate(selected, 1):
        out_path = out_dir / f"{job['job_id']}.json"
        if out_path.exists():
            rec = json.loads(out_path.read_text(encoding="utf-8"))
            if rec.get("done_reason") != "network_error" and "parse_ok" in rec:
                records.append(rec)
                continue

        diff_text = Path(job["diff_path"]).read_text(encoding="utf-8")
        diff_sha = hashlib.sha256(diff_text.encode("utf-8")).hexdigest()
        sys_prompt, user_prompt, prompt_sha = build_review_prompt(diff_text, "p1")

        tau = job["temperature"]
        options = {
            "temperature": tau,
            "seed": job["seed"],
            "num_ctx": 8192,
            "num_predict": 8192,
            "repeat_penalty": 1.0,
            "top_p": 1.0 if tau == 0.0 else 0.95,
            "top_k": 1 if tau == 0.0 else 40,
        }

        res = client.chat_review(model, sys_prompt, user_prompt, options)
        while res["done_reason"] == "network_error":
            time.sleep(10.0)
            res = client.chat_review(model, sys_prompt, user_prompt, options)

        if not res["parse_ok"] and res["done_reason"] != "network_error":
            time.sleep(1.0)
            retry_res = client.chat_review(model, sys_prompt, user_prompt, options)
            if retry_res["parse_ok"]:
                res = retry_res

        rec = {
            "job_id": job["job_id"],
            "ts_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "model": model,
            "pr_id": job["pr_id"],
            "condition": job["condition"],
            "temperature": tau,
            "seed": job["seed"],
            "prompt_sha256": prompt_sha,
            "diff_sha256": diff_sha,
            "options": options,
            "parse_ok": res["parse_ok"],
            "parse_error": res["parse_error"],
            "inconsistent": res["inconsistent"],
            "done_reason": res["done_reason"],
            "prompt_eval_count": res["prompt_eval_count"],
            "eval_count": res["eval_count"],
            "total_duration_ns": res["total_duration_ns"],
            "parsed": res["parsed"],
            "content_raw": res["content_raw"],
            "thinking_raw": res["thinking_raw"],
        }
        tmp = out_path.with_suffix(".json.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(rec, f, indent=2)
        os.replace(tmp, out_path)
        records.append(rec)

        if i % 10 == 0 or i == len(selected):
            ok_cnt = sum(bool(r["parse_ok"]) for r in records)
            len_cnt = sum(r["done_reason"] == "length" for r in records)
            print(f"  [{i}/{len(selected)}] parse_ok={ok_cnt}/{i} ({ok_cnt/i:.1%}) | length={len_cnt}", flush=True)

    # Final quality-only gate summary
    n = len(records)
    ok_n = sum(bool(r["parse_ok"]) for r in records)
    stop_n = sum(r["done_reason"] == "stop" for r in records)
    len_n = sum(r["done_reason"] == "length" for r in records)
    inc_n = sum(bool(r["inconsistent"]) for r in records)
    evals = sorted(r.get("eval_count", 0) for r in records)
    durs = sorted(r.get("total_duration_ns", 0) / 1e9 for r in records)

    print("\n=== DEV-004 NEMOTRON 100-JOB PILOT GATE SUMMARY (NO FLIPS) ===", flush=True)
    print(f"Total: {n} | parse_ok: {ok_n}/{n} ({ok_n/n:.3f}) | stop: {stop_n/n:.3f} | length: {len_n}/{n} ({len_n/n:.3f}) | inconsistent: {inc_n/n:.3f}", flush=True)
    print(f"eval_count median: {evals[n//2]} | duration median: {durs[n//2]:.2f}s", flush=True)
    print("By temp:", flush=True)
    for t in sorted({r["temperature"] for r in records}):
        sub = [r for r in records if r["temperature"] == t]
        print(f"  tau={t}: n={len(sub)}, parse_ok={sum(bool(r['parse_ok']) for r in sub)/len(sub):.3f}, length={sum(r['done_reason']=='length' for r in sub)}", flush=True)


if __name__ == "__main__":
    main()
