"""
t3_comments.py — Comment Stripping Transformation (T3)
Removes standard inline and full-line '#' comments from Python code/patches.
Preserves:
- Tool directives: # noqa, # type:, # pragma, # fmt:, # isort:
- Docstrings (multiline strings used as documentation or doctests)
- Hash characters inside string literals
"""

import io
import re
import tokenize

PRESERVED_DIRECTIVES = ("# noqa", "# type:", "# pragma", "# fmt:", "# isort:")

def strip_comments_from_source(source_code: str) -> tuple[str, int]:
    """Strips comments from a Python source string while preserving directives and AST."""
    n_removed = 0
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source_code).readline))
    except Exception:
        # Fallback to line-by-line if code snippet is an incomplete fragment
        return _fallback_strip(source_code)

    filtered = []
    for tok in tokens:
        if tok.type == tokenize.COMMENT:
            val = tok.string.strip()
            if any(val.startswith(p) for p in PRESERVED_DIRECTIVES):
                filtered.append(tok)
            else:
                n_removed += 1
                # Replace with whitespace to preserve column numbers
                filtered.append(tokenize.TokenInfo(tokenize.COMMENT, "", tok.start, tok.end, tok.line))
        else:
            filtered.append(tok)

    try:
        new_source = tokenize.untokenize(filtered)
        # Clean trailing whitespace on lines
        cleaned_lines = [line.rstrip() for line in new_source.splitlines()]
        return "\n".join(cleaned_lines), n_removed
    except Exception:
        return _fallback_strip(source_code)

def _fallback_strip(code: str) -> tuple[str, int]:
    n_removed = 0
    out_lines = []
    for line in code.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            if any(stripped.startswith(p) for p in PRESERVED_DIRECTIVES):
                out_lines.append(line)
            else:
                n_removed += 1
        else:
            out_lines.append(line)
    return "\n".join(out_lines), n_removed

def apply_t3_to_diff(diff_text: str) -> dict:
    """Applies T3 to unified diff text, modifying only added lines (+) to avoid corrupting patch context."""
    lines = diff_text.splitlines()
    new_lines = []
    n_sites = 0

    for line in lines:
        if line.startswith("+") and not line.startswith("+++"):
            code_part = line[1:]
            stripped, count = strip_comments_from_source(code_part)
            if count > 0:
                n_sites += count
                # If the line was entirely a comment, keep a clean empty added line or omit
                if stripped.strip():
                    new_lines.append("+" + stripped)
                else:
                    new_lines.append("+")
            else:
                new_lines.append(line)
        else:
            new_lines.append(line)

    transformed = "\n".join(new_lines)
    return {
        "transformed_diff": transformed,
        "no_op": (n_sites == 0),
        "n_sites": n_sites,
        "rule": "T3_comments"
    }
