import json
from pathlib import Path
from collections import defaultdict
import sys

def main():
    runs_dir = Path("runs/qwen3-coder_latest")
    if not runs_dir.exists():
        print("Runs dir does not exist.", flush=True)
        return

    runs = list(runs_dir.glob("*.json"))
    print(f"Loaded {len(runs)} JSON files from {runs_dir}...", flush=True)

    by_key = defaultdict(dict)
    parse_errors = 0

    for r in runs:
        try:
            with open(r, "r", encoding="utf-8") as f:
                d = json.load(f)
            if not d.get("parse_ok") or not d.get("parsed"):
                parse_errors += 1
                continue
            pr = d["pr_id"]
            cond = d["condition"]
            tau = float(d["temperature"])
            seed = int(d["seed"])
            rep = d.get("rep", 0)
            v = d["parsed"]["verdict"]
            by_key[(pr, tau, seed, rep)][cond] = v
        except Exception:
            parse_errors += 1

    print(f"Total valid runs: {len(runs) - parse_errors} (Parse errors: {parse_errors})", flush=True)
    print(f"Total unique evaluated tuples (PR, tau, seed, rep): {len(by_key)}", flush=True)

    # Flips relative to orig
    flips = defaultdict(lambda: [0, 0])
    for (pr, tau, seed, rep), conds in by_key.items():
        if "orig" not in conds:
            continue
        v_orig = conds["orig"]
        for c, v_c in conds.items():
            if c == "orig":
                continue
            flips[(c, tau)][1] += 1
            if v_c != v_orig:
                flips[(c, tau)][0] += 1

    print("\n--- FLIP RATES RELATIVE TO ORIGINAL ---", flush=True)
    for (c, tau), (flip_cnt, tot) in sorted(flips.items()):
        if tot > 0:
            pct = (flip_cnt / tot) * 100.0
            print(f"Condition {c:5s} | tau={tau:.1f} : {pct:5.1f}% ({flip_cnt}/{tot})", flush=True)

if __name__ == "__main__":
    main()
