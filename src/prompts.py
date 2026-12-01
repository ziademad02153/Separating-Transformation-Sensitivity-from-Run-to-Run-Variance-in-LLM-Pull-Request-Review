"""
prompts.py — Review Prompt Construction and Hashing
Implements PLAN.md Section 8.1, 8.2, 8.3, 8.4:
- P1 primary review prompt
- P2 prompt sensitivity variant
- SHA-256 fingerprinting of exact prompt text
"""

import hashlib
from pathlib import Path
import yaml

_PROMPTS_CACHE = None

def _load_prompts():
    global _PROMPTS_CACHE
    if _PROMPTS_CACHE is None:
        cfg_path = Path(__file__).parent.parent / "config" / "prompts.yaml"
        if not cfg_path.exists():
            raise FileNotFoundError(f"Prompts config not found: {cfg_path}")
        with open(cfg_path, "r", encoding="utf-8") as f:
            _PROMPTS_CACHE = yaml.safe_load(f)
    return _PROMPTS_CACHE

def build_review_prompt(diff_text: str, variant: str = "p1") -> tuple[str, str, str]:
    """
    Constructs system prompt, user prompt, and SHA-256 fingerprint for a given diff.
    variant: 'p1' (default) or 'p2_sensitivity'
    Returns: (system_content, user_content, prompt_sha256)
    """
    prompts = _load_prompts()
    
    if variant in ("p1", "P1"):
        p_cfg = prompts["p1"]
    elif variant in ("p2", "P2", "p2_sensitivity"):
        p_cfg = prompts["p2_sensitivity"]
    else:
        raise ValueError(f"Unknown prompt variant: {variant}")

    system_content = p_cfg["system"].strip()
    user_template = p_cfg["user_template"]
    user_content = user_template.replace("{DIFF}", diff_text).strip()

    full_payload = f"SYSTEM:\n{system_content}\nUSER:\n{user_content}"
    prompt_sha256 = hashlib.sha256(full_payload.encode("utf-8")).hexdigest()

    return system_content, user_content, prompt_sha256
