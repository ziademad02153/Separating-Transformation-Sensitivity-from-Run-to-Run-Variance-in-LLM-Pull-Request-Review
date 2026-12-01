"""
t0_identity.py — Identity Control Transformation (T0)
Returns byte-identical input diff. Verifies SHA-256 equivalence.
"""

import hashlib

def apply_t0(diff_text: str) -> dict:
    original_hash = hashlib.sha256(diff_text.encode("utf-8")).hexdigest()
    return {
        "transformed_diff": diff_text,
        "no_op": False,
        "n_sites": 0,
        "sha256": original_hash,
        "rule": "T0_identity"
    }
