import json
from pathlib import Path

runs = list(Path("runs/gpt-oss_20b").glob("*.json"))
ok_cnt = 0
net_err_cnt = 0
parse_err_cnt = 0
net_files = []

for f in runs:
    try:
        with open(f, "r", encoding="utf-8") as fp:
            d = json.load(fp)
        if d.get("parse_ok"):
            ok_cnt += 1
        elif d.get("done_reason") == "network_error":
            net_err_cnt += 1
            net_files.append(f)
        else:
            parse_err_cnt += 1
    except Exception:
        pass

print(f"Total gpt-oss files: {len(runs)}", flush=True)
print(f"Valid OK runs: {ok_cnt}", flush=True)
print(f"Network error runs: {net_err_cnt}", flush=True)
print(f"True parse error runs: {parse_err_cnt}", flush=True)

# Also check qwen and nemotron
qwen_cnt = len(list(Path("runs/qwen3-coder_latest").glob("*.json")))
nemo_cnt = len(list(Path("runs/nemotron-cascade-2_latest").glob("*.json")))
print(f"Qwen runs: {qwen_cnt}", flush=True)
print(f"Nemotron runs: {nemo_cnt}", flush=True)
