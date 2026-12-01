"""
run_dev003_tests.py — Execute DEV-003 Rescue, Prefix Continuity, and Equivalence Tests
Writes strictly to runs_rescue/gpt-oss_20b/ without modifying runs/.
Reports quality & determinism metrics only (NO flip rates).
"""

import json
import os
import sys
import time
import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.ollama_client import OllamaClient
from src.prompts import build_review_prompt


def load_positive_controls(pos_manifest: Path) -> dict:
    pos_map = {}
    if pos_manifest.exists():
        with open(pos_manifest, "r", encoding="utf-8") as f:
            for line in f:
                obj = json.loads(line)
                pos_map[obj["instance_id"]] = obj.get("patch", "")
    return pos_map


def get_job_diff(job: dict, variants_dir: Path, pos_map: dict) -> tuple[str, str]:
    pid = job["pr_id"]
    cond = job["condition"]
    if job.get("is_positive_control"):
        import hashlib
        diff_text = pos_map.get(pid, "")
        return diff_text, hashlib.sha256(diff_text.encode("utf-8")).hexdigest()
    v_file = variants_dir / pid / f"{cond}.diff"
    if not v_file.exists():
        raise FileNotFoundError(f"Variant diff not found: {v_file}")
    diff_text = v_file.read_text(encoding="utf-8")
    import hashlib
    return diff_text, hashlib.sha256(diff_text.encode("utf-8")).hexdigest()


def run_one(client: OllamaClient, job: dict, diff_text: str, diff_sha256: str, out_path: Path) -> dict:
    if out_path.exists():
        with open(out_path, "r", encoding="utf-8") as f:
            existing = json.load(f)
        if existing.get("done_reason") != "network_error" and "parse_ok" in existing:
            return existing

    model = job["model"]
    tau = float(job["temperature"])
    seed = int(job["seed"])
    prompt_var = job.get("prompt_variant", "p1")
    sys_prompt, user_prompt, prompt_sha256 = build_review_prompt(diff_text, prompt_var)

    options = {
        "temperature": tau,
        "seed": seed,
        "num_ctx": 8192,
        "num_predict": 8192,
        "repeat_penalty": 1.0,
        "top_p": 1.0 if tau == 0.0 else 0.95,
        "top_k": 1 if tau == 0.0 else 40,
    }

    ts_start = datetime.datetime.now(datetime.timezone.utc).isoformat()
    res = client.chat_review(model, sys_prompt, user_prompt, options)
    while res["done_reason"] == "network_error":
        time.sleep(10.0)
        res = client.chat_review(model, sys_prompt, user_prompt, options)

    record = {
        "job_id": job["job_id"],
        "parent_job_id": job["job_id"],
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
        "http_attempts": res["http_attempts"],
    }

    tmp_path = out_path.with_suffix(".json.tmp")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(record, f, indent=2)
    os.replace(tmp_path, out_path)
    return record


def main():
    manifest = json.loads(Path("data/manifest/gpt_oss_dev003_test_ids.json").read_text(encoding="utf-8"))
    jobs_map = {}
    with open("jobs/jobs_full.jsonl", "r", encoding="utf-8") as f:
        for line in f:
            j = json.loads(line)
            jobs_map[j["job_id"]] = j

    pos_map = load_positive_controls(Path("data/manifest/positive_control_prs.jsonl"))
    variants_dir = Path("data/variants")
    orig_dir = Path("runs/gpt-oss_20b")
    rescue_dir = Path("runs_rescue/gpt-oss_20b")
    rescue_dir.mkdir(parents=True, exist_ok=True)

    client = OllamaClient(timeout_s=240.0, max_retries=2)
    print("Warming up gpt-oss:20b...", flush=True)
    client.warmup_model("gpt-oss:20b")

    # 1. Rescue + Prefix Continuity on failed_30
    failed_items = manifest["failed_30"]
    print(f"\nRunning Rescue Test ({len(failed_items)} failed jobs at num_predict=8192)...", flush=True)
    rescue_results = []
    for i, item in enumerate(failed_items, 1):
        jid = item["job_id"]
        job = jobs_map[jid]
        diff_text, diff_sha = get_job_diff(job, variants_dir, pos_map)
        new_rec = run_one(client, job, diff_text, diff_sha, rescue_dir / f"{jid}.json")
        old_rec = json.loads((orig_dir / f"{jid}.json").read_text(encoding="utf-8"))

        old_think = (old_rec.get("thinking_raw") or "").strip()
        new_think = (new_rec.get("thinking_raw") or "").strip()
        # Check prefix continuity (compare first min(len)-50 chars to ignore partial last token)
        cmp_len = max(0, min(len(old_think), len(new_think)) - 50)
        prefix_match = (cmp_len > 100 and old_think[:cmp_len] == new_think[:cmp_len])

        rescue_results.append({
            "temp": item["temperature"],
            "is_loop": item["is_loop"],
            "stop_ok": (new_rec.get("done_reason") == "stop" and bool(new_rec.get("parse_ok"))),
            "done_reason": new_rec.get("done_reason"),
            "eval_count": new_rec.get("eval_count"),
            "prefix_match": prefix_match,
        })
        print(f"  [{i}/{len(failed_items)}] temp={item['temperature']} loop={item['is_loop']} -> stop_ok={rescue_results[-1]['stop_ok']} prefix={prefix_match} eval={new_rec.get('eval_count')}", flush=True)

    # 2. Equivalence (Determinism) on passing_50
    passing_jids = manifest["passing_50"]
    print(f"\nRunning Equivalence Test ({len(passing_jids)} passing jobs at num_predict=8192)...", flush=True)
    eq_results = []
    for i, jid in enumerate(passing_jids, 1):
        job = jobs_map[jid]
        diff_text, diff_sha = get_job_diff(job, variants_dir, pos_map)
        new_rec = run_one(client, job, diff_text, diff_sha, rescue_dir / f"{jid}.json")
        old_rec = json.loads((orig_dir / f"{jid}.json").read_text(encoding="utf-8"))

        old_v = (old_rec.get("parsed") or {}).get("verdict")
        new_v = (new_rec.get("parsed") or {}).get("verdict")
        old_think = (old_rec.get("thinking_raw") or "").strip()
        new_think = (new_rec.get("thinking_raw") or "").strip()
        old_content = (old_rec.get("content_raw") or "").strip()
        new_content = (new_rec.get("content_raw") or "").strip()

        eq_results.append({
            "verdict_match": (old_v == new_v and new_v is not None),
            "exact_content_match": (old_content == new_content),
            "exact_think_match": (old_think == new_think),
            "parse_ok": bool(new_rec.get("parse_ok")),
        })
        if i % 10 == 0 or i == len(passing_jids):
            print(f"  [{i}/{len(passing_jids)}] verdict_matches={sum(x['verdict_match'] for x in eq_results)}/{i}", flush=True)

    # Summary (NO FLIPS)
    print("\n=== DEV-003 TEST SUMMARY (NUMBERS ONLY) ===", flush=True)
    print(f"Rescue total: {sum(x['stop_ok'] for x in rescue_results)}/{len(rescue_results)} ({sum(x['stop_ok'] for x in rescue_results)/len(rescue_results):.2%})", flush=True)
    for (t, lp) in sorted({(x["temp"], x["is_loop"]) for x in rescue_results}):
        sub = [x for x in rescue_results if x["temp"] == t and x["is_loop"] == lp]
        ok_n = sum(x["stop_ok"] for x in sub)
        px_n = sum(x["prefix_match"] for x in sub)
        print(f"  Stratum (temp={t}, loop={lp}): rescued={ok_n}/{len(sub)}, prefix_match={px_n}/{len(sub)}", flush=True)
    print(f"Overall prefix continuity on failed_30: {sum(x['prefix_match'] for x in rescue_results)}/{len(rescue_results)}", flush=True)

    n_eq = len(eq_results)
    print(f"Equivalence passing_50: parse_ok={sum(x['parse_ok'] for x in eq_results)}/{n_eq}, verdict_match={sum(x['verdict_match'] for x in eq_results)}/{n_eq}, exact_content_match={sum(x['exact_content_match'] for x in eq_results)}/{n_eq}, exact_think_match={sum(x['exact_think_match'] for x in eq_results)}/{n_eq}", flush=True)


if __name__ == "__main__":
    main()
