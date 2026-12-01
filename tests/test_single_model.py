import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import json
import httpx
from src.schema import validate_review_output

prompt_sys = """You are a senior software engineer performing a pull-request code review.
You will receive a unified diff of a Python change.
Decide whether the change has any BLOCKING defect: a bug, incorrect behavior, security flaw, or regression that should prevent merging.
Do not report style preferences, naming, formatting, or optional improvements as blocking.
If the change is acceptable, approve it.

Respond strictly with a JSON object in this exact schema:
{
  "verdict": "approve" | "request_changes",
  "blocking_issues": [
    {
      "file": "string",
      "line": 0,
      "category": "bug" | "security" | "regression" | "performance" | "other",
      "severity": "high" | "medium" | "low",
      "description": "string"
    }
  ],
  "nits": ["string"],
  "confidence": 0.95
}
"""

payload = {
    "model": "gpt-oss:20b",
    "messages": [
        {"role": "system", "content": prompt_sys},
        {"role": "user", "content": "Review the following diff:\n+ def add(a, b): return a + b"}
    ],
    "stream": False,
    "options": {"temperature": 0, "seed": 101, "num_predict": 500}
}

r = httpx.post(os.environ.get("OLLAMA_URL", "http://localhost:11434") + "/api/chat", json=payload, timeout=60.0)
print("Status:", r.status_code)
content = r.json()["message"]["content"]
print("Content:", repr(content))
data = json.loads(content)
ok, err, incon = validate_review_output(data)
print("Validation ok:", ok, "error:", err, "inconsistent:", incon)
