"""
ollama_client.py — Robust Ollama API Client for LLM Review Experiment
Implements PLAN.md Section 8.3, 8.6, 8.7, 8.8:
- Connects to Ollama /api/chat
- Exponential backoff & retry on connection drops
- Robust JSON extraction with schema validation
- Extraction of reasoning tokens (thinking) and performance metrics
- Model lifecycle management (warmup, unload)
"""

import json
import os
import re
import time
from typing import Any, Optional
import httpx
import yaml
from pathlib import Path

from src.schema import validate_review_output

class OllamaClient:
    def __init__(self, base_url: str = os.environ.get("OLLAMA_URL", "http://localhost:11434"), timeout_s: float = 180.0, max_retries: int = 2):
        self.base_url = base_url.rstrip("/")
        self.timeout_s = timeout_s
        self.max_retries = max_retries

    def chat_review(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        options: dict,
        use_schema_constraint: bool = False
    ) -> dict:
        """
        Executes a single code review LLM call against Ollama.
        Returns a dictionary compliant with PLAN.md Section 8.8.
        """
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "stream": False,
            "keep_alive": "30m",
            "options": options
        }

        # Prompt-only JSON is the pre-registered robust standard to avoid grammar collisions
        if use_schema_constraint:
            payload["format"] = "json"

        endpoint = f"{self.base_url}/api/chat"
        http_attempts = 0
        response_data = None
        last_error = ""

        # HTTP Retry Loop
        for attempt in range(1, self.max_retries + 2):
            http_attempts = attempt
            try:
                with httpx.Client(timeout=self.timeout_s) as client:
                    resp = client.post(endpoint, json=payload)
                    if resp.status_code == 200:
                        response_data = resp.json()
                        break
                    else:
                        last_error = f"HTTP_{resp.status_code}_{resp.text[:150]}"
            except Exception as e:
                last_error = f"{type(e).__name__}: {str(e)}"

            if attempt <= self.max_retries:
                time.sleep(3.0 * attempt)

        # Handle Complete Network/HTTP Failure
        if response_data is None:
            return {
                "parse_ok": False,
                "parse_error": f"NetworkFailure: {last_error}",
                "inconsistent": False,
                "http_attempts": http_attempts,
                "content_raw": "",
                "thinking_raw": "",
                "parsed": None,
                "done_reason": "network_error",
                "prompt_eval_count": 0,
                "eval_count": 0,
                "total_duration_ns": 0,
                "load_duration_ns": 0,
                "eval_duration_ns": 0
            }

        # Extract Raw Fields
        message = response_data.get("message", {})
        raw_content = message.get("content", "")
        raw_thinking = message.get("thinking", "")

        # Extract <think> tags if embedded in content
        if "<think>" in raw_content and "</think>" in raw_content:
            m_think = re.search(r"<think>(.*?)</think>", raw_content, re.DOTALL)
            if m_think:
                raw_thinking = m_think.group(1).strip()
                raw_content = raw_content[:m_think.start()] + raw_content[m_think.end():]

        done_reason = response_data.get("done_reason", "unknown")
        prompt_eval_count = response_data.get("prompt_eval_count", 0)
        eval_count = response_data.get("eval_count", 0)
        total_duration_ns = response_data.get("total_duration", 0)
        load_duration_ns = response_data.get("load_duration", 0)
        eval_duration_ns = response_data.get("eval_duration", 0)

        # Parse & Validate Output (Section 8.7)
        parsed_obj, parse_err, is_inconsistent = self._parse_json_content(raw_content)

        return {
            "parse_ok": (parsed_obj is not None and not parse_err),
            "parse_error": parse_err,
            "inconsistent": is_inconsistent,
            "http_attempts": http_attempts,
            "content_raw": raw_content,
            "thinking_raw": raw_thinking,
            "parsed": parsed_obj,
            "done_reason": done_reason,
            "prompt_eval_count": prompt_eval_count,
            "eval_count": eval_count,
            "total_duration_ns": total_duration_ns,
            "load_duration_ns": load_duration_ns,
            "eval_duration_ns": eval_duration_ns
        }

    def _parse_json_content(self, text: str) -> tuple[Optional[dict], str, bool]:
        """Extracts JSON and validates against REVIEW_OUTPUT_SCHEMA."""
        text = text.strip()
        if not text:
            return None, "EmptyContent", False

        # Try direct parse
        try:
            parsed = json.loads(text)
            ok, err, incon = validate_review_output(parsed)
            if ok:
                return parsed, "", incon
            return parsed, err, incon
        except Exception:
            pass

        # Try finding markdown code block ```json ... ```
        m_block = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if m_block:
            try:
                parsed = json.loads(m_block.group(1))
                ok, err, incon = validate_review_output(parsed)
                if ok:
                    return parsed, "", incon
                return parsed, err, incon
            except Exception:
                pass

        # Try finding outer braces { ... }
        start_idx = text.find("{")
        end_idx = text.rfind("}")
        if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
            candidate = text[start_idx:end_idx + 1]
            try:
                parsed = json.loads(candidate)
                ok, err, incon = validate_review_output(parsed)
                if ok:
                    return parsed, "", incon
                return parsed, err, incon
            except Exception as e:
                return None, f"JSONDecodeError: {str(e)}", False

        return None, "NoValidJSONFound", False

    def unload_model(self, model: str) -> bool:
        """Unloads model from VRAM by issuing keep_alive=0."""
        try:
            with httpx.Client(timeout=30.0) as client:
                client.post(f"{self.base_url}/api/chat", json={
                    "model": model,
                    "messages": [],
                    "keep_alive": 0
                })
            return True
        except Exception:
            return False

    def warmup_model(self, model: str) -> bool:
        """Warms up the model in VRAM."""
        try:
            with httpx.Client(timeout=180.0) as client:
                r = client.post(f"{self.base_url}/api/chat", json={
                    "model": model,
                    "messages": [{"role": "user", "content": "ping"}],
                    "stream": False,
                    "keep_alive": "30m",
                    "options": {"num_predict": 1}
                })
            return r.status_code == 200
        except Exception:
            return False
