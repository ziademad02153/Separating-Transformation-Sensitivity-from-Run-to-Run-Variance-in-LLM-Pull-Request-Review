"""
test_harness.py — Unit Tests for Review Harness (PLAN.md Section 18.2)
Tests:
- Schema validation
- Consistency enforcement (request_changes <=> blocking_issues >= 1)
- JSON extraction from markdown blocks and plain text
- Prompt builder and SHA-256 fingerprinting
- Live OllamaClient integration
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.schema import validate_review_output, REVIEW_OUTPUT_SCHEMA
from src.prompts import build_review_prompt
from src.ollama_client import OllamaClient

def test_schema_valid_approve():
    data = {
        "verdict": "approve",
        "blocking_issues": [],
        "nits": ["consider renaming foo"],
        "confidence": 0.95
    }
    ok, err, incon = validate_review_output(data)
    assert ok, f"Expected valid, got error: {err}"
    assert not incon, "Expected consistent"
    print("[PASS] test_schema_valid_approve")

def test_schema_valid_request_changes():
    data = {
        "verdict": "request_changes",
        "blocking_issues": [
            {
                "file": "foo.py",
                "line": 42,
                "category": "bug",
                "severity": "high",
                "description": "Index out of bounds"
            }
        ],
        "nits": [],
        "confidence": 0.99
    }
    ok, err, incon = validate_review_output(data)
    assert ok, f"Expected valid, got error: {err}"
    assert not incon, "Expected consistent"
    print("[PASS] test_schema_valid_request_changes")

def test_schema_inconsistency():
    # request_changes but 0 blocking issues -> inconsistent!
    data1 = {
        "verdict": "request_changes",
        "blocking_issues": [],
        "nits": ["style"],
        "confidence": 0.8
    }
    ok1, _, incon1 = validate_review_output(data1)
    assert ok1
    assert incon1, "Should be flagged inconsistent"

    # approve but has blocking issues -> inconsistent!
    data2 = {
        "verdict": "approve",
        "blocking_issues": [
            {
                "file": "a.py",
                "line": 1,
                "category": "security",
                "severity": "high",
                "description": "SQL injection"
            }
        ],
        "nits": [],
        "confidence": 0.5
    }
    ok2, _, incon2 = validate_review_output(data2)
    assert ok2
    assert incon2, "Should be flagged inconsistent"
    print("[PASS] test_schema_inconsistency")

def test_json_extraction():
    client = OllamaClient()

    # Raw JSON
    raw = '{"verdict": "approve", "blocking_issues": [], "nits": [], "confidence": 1.0}'
    obj, err, _ = client._parse_json_content(raw)
    assert obj is not None and obj["verdict"] == "approve"

    # Markdown fenced block
    fenced = 'Here is my review:\n```json\n{"verdict": "approve", "blocking_issues": [], "nits": [], "confidence": 0.9}\n```\nHope it helps!'
    obj2, err2, _ = client._parse_json_content(fenced)
    assert obj2 is not None and obj2["confidence"] == 0.9

    # Text with surrounding chatter
    chatter = 'Review result: {"verdict": "approve", "blocking_issues": [], "nits": ["minor"], "confidence": 0.85} Thanks!'
    obj3, err3, _ = client._parse_json_content(chatter)
    assert obj3 is not None and len(obj3["nits"]) == 1
    print("[PASS] test_json_extraction")

def test_prompt_builder():
    diff = "+ def foo(): pass"
    s1, u1, sha1 = build_review_prompt(diff, "p1")
    assert "BLOCKING defect" in s1
    assert "+ def foo(): pass" in u1
    assert len(sha1) == 64

    # P2 prompt sensitivity
    s2, u2, sha2 = build_review_prompt(diff, "p2")
    assert "principal software engineer" in s2
    assert sha1 != sha2
    print("[PASS] test_prompt_builder")

def test_live_ollama_review():
    client = OllamaClient(timeout_s=180.0)
    sys_p, usr_p, _ = build_review_prompt("+ def add(a, b): return a + b", "p1")
    opts = {"temperature": 0, "seed": 101, "num_ctx": 8192, "num_predict": 500}
    res = client.chat_review("qwen3-coder:latest", sys_p, usr_p, opts)
    assert res["parse_ok"], f"Review failed to parse: {res['parse_error']} | Raw: {res['content_raw']}"
    assert res["parsed"]["verdict"] in ("approve", "request_changes")
    print(f"[PASS] test_live_ollama_review (verdict={res['parsed']['verdict']}, eval_count={res['eval_count']})")

if __name__ == "__main__":
    print("Running Review Harness Unit Tests...")
    test_schema_valid_approve()
    test_schema_valid_request_changes()
    test_schema_inconsistency()
    test_json_extraction()
    test_prompt_builder()
    test_live_ollama_review()
    print("ALL HARNESS UNIT TESTS PASSED SUCCESSFULLY!")
