"""
t1_rename.py — Identifier Normalization Transformation (T1)
Renames a local variable within the diff patch to a neutral name from transform_wordlist.txt.
"""

import builtins
import keyword
import re
from pathlib import Path

BUILTIN_NAMES = set(dir(builtins)) | set(keyword.kwlist) | {"self", "cls"}

def load_wordlist():
    wl_path = Path(__file__).resolve().parents[2] / "config" / "transform_wordlist.txt"
    if wl_path.exists():
        with open(wl_path, "r", encoding="utf-8") as f:
            words = [line.strip() for line in f if line.strip()]
            if words:
                return words
    return ["var", "val", "item", "elem", "node", "entry", "buf", "obj", "idx", "res"]

WORDLIST = load_wordlist()

def apply_t1_to_diff(diff_text: str) -> dict:
    lines = diff_text.splitlines()
    
    # 1. Identify candidate local variables assigned in added lines
    candidates = []
    for line in lines:
        if line.startswith("+") and not line.startswith("+++"):
            code = line[1:].strip()
            # Match: var = expr (simple assignment)
            m = re.match(r"^([a-zA-Z_][a-zA-Z0-9_]*)\s*=[^=]", code)
            if m:
                target = m.group(1)
                if (target not in BUILTIN_NAMES and 
                    not target.startswith("__") and 
                    len(target) > 1 and
                    target not in candidates):
                    candidates.append(target)
            # Match: for var in iterable:
            m_for = re.match(r"^for\s+([a-zA-Z_][a-zA-Z0-9_]*)\s+in\b", code)
            if m_for:
                target = m_for.group(1)
                if (target not in BUILTIN_NAMES and 
                    not target.startswith("__") and 
                    len(target) > 1 and
                    target not in candidates):
                    candidates.append(target)
            # Match: with ... as var:
            m_with = re.search(r"\bas\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*:", code)
            if m_with:
                target = m_with.group(1)
                if (target not in BUILTIN_NAMES and 
                    not target.startswith("__") and 
                    len(target) > 1 and
                    target not in candidates):
                    candidates.append(target)

    if not candidates:
        return {
            "transformed_diff": diff_text,
            "no_op": True,
            "n_sites": 0,
            "rule": "T1_rename_locals"
        }

    # Pick first valid candidate and replacement word
    target = candidates[0]
    replacement = f"{WORDLIST[0]}_1"

    new_lines = []
    n_sites = 0
    pattern = re.compile(rf"\b{re.escape(target)}\b")

    for line in lines:
        if line.startswith("+") and not line.startswith("+++"):
            code = line[1:]
            new_code, count = pattern.subn(replacement, code)
            if count > 0:
                n_sites += count
                new_lines.append("+" + new_code)
            else:
                new_lines.append(line)
        else:
            new_lines.append(line)

    transformed = "\n".join(new_lines)
    return {
        "transformed_diff": transformed,
        "no_op": (n_sites == 0),
        "n_sites": n_sites,
        "original_target": target,
        "replacement": replacement,
        "rule": "T1_rename_locals"
    }

def rename_local_variables(code: str) -> tuple[str, int]:
    import ast
    try:
        tree = ast.parse(code)
    except Exception:
        return code, 0

    # Check for unsafe introspection calls
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in ("eval", "exec", "locals", "vars", "globals"):
                return code, 0

    params = set()
    assigned = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for a in node.args.args + node.args.kwonlyargs:
                params.add(a.arg)
            if node.args.vararg:
                params.add(node.args.vararg.arg)
            if node.args.kwarg:
                params.add(node.args.kwarg.arg)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            if node.id not in BUILTIN_NAMES and not node.id.startswith("__"):
                assigned.add(node.id)

    candidates = [v for v in sorted(assigned) if v not in params]
    if not candidates:
        return code, 0

    target = candidates[0]
    replacement = f"{WORDLIST[0]}_1"
    pat = re.compile(rf"\b{re.escape(target)}\b")
    new_code, count = pat.subn(replacement, code)
    return new_code, count
