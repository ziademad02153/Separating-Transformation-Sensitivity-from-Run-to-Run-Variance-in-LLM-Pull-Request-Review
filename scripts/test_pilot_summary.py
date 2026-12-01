import json
from pathlib import Path
from collections import defaultdict

runs = list(Path("runs/qwen3-coder_latest").glob("*.json"))

# Group by pr_id -> condition -> verdict @ tau=0, rep=0
pr_cond_v = defaultdict(dict)
for r in runs:
    data = json.load(open(r))
    if not data.get("is_positive_control") and float(data.get("temperature", 0.0)) == 0.0 and data.get("rep") == 0:
        pid = data.get("pr_id")
        cond = data.get("condition")
        parsed = data.get("parsed")
        if parsed and data.get("parse_ok"):
            pr_cond_v[pid][cond] = parsed.get("verdict")

print("\n=== Pairwise Flip Rate vs orig (tau=0) ===")
print(f"{'Condition':<10} {'Total Pairs':<12} {'Flips':<10} {'Flip Rate':<10}")
for cond in ["T0", "T1", "T2", "T3", "T4", "N"]:
    pairs = 0
    flips = 0
    for pid, c_dict in pr_cond_v.items():
        if "orig" in c_dict and cond in c_dict:
            pairs += 1
            if c_dict["orig"] != c_dict[cond]:
                flips += 1
    rate = (flips / pairs) if pairs > 0 else 0.0
    print(f"{cond:<10} {pairs:<12d} {flips:<10d} {rate:.1%}")

# Determinism noise floor: orig rep 0 vs rep 1 and rep 2
det_flips = 0
det_pairs = 0
pr_det = defaultdict(dict)
for r in runs:
    data = json.load(open(r))
    if data.get("condition") == "orig" and not data.get("is_positive_control") and float(data.get("temperature", 0.0)) == 0.0:
        pid = data.get("pr_id")
        rep = data.get("rep", 0)
        parsed = data.get("parsed")
        if parsed and data.get("parse_ok"):
            pr_det[pid][rep] = parsed.get("verdict")

for pid, rep_dict in pr_det.items():
    if 0 in rep_dict:
        base = rep_dict[0]
        for rep in (1, 2):
            if rep in rep_dict:
                det_pairs += 1
                if base != rep_dict[rep]:
                    det_flips += 1

det_rate = (det_flips / det_pairs) if det_pairs > 0 else 0.0
print(f"\nNoise Floor (Determinism at tau=0): {det_flips}/{det_pairs} flips ({det_rate:.1%})")
