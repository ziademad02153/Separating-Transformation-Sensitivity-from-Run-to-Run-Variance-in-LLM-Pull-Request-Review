import os
import httpx

candidates = [
    "deepseek-coder:6.7b",
    "codegemma:latest",
    "qwen3.5:35b-a3b",
    "gpt-oss:20b",
    "nemotron-cascade-2:latest",
    "deepseek-r1:7b"
]

for m in candidates:
    print(f"\nTesting {m}...")
    try:
        r = httpx.post(os.environ.get("OLLAMA_URL", "http://localhost:11434") + "/api/chat", json={
            "model": m,
            "messages": [{"role": "user", "content": "respond with {\"status\": \"ok\"}"}],
            "stream": False,
            "options": {"temperature": 0, "num_predict": 50}
        }, timeout=60.0)
        print(f"{m} status: {r.status_code}")
        if r.status_code == 200:
            print("content:", repr(r.json()["message"]["content"].strip()))
    except Exception as e:
        print(f"{m} failed:", type(e).__name__)
