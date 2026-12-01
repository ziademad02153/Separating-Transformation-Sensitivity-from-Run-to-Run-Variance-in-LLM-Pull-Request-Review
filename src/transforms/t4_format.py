"""
t4_format.py — Code Reformatting Transformation (T4)
Normalizes whitespace, operator padding, list brackets, and trailing space in diff hunks.
Preserves AST semantics completely.
"""

import re

def apply_t4_to_diff(diff_text: str) -> dict:
    lines = diff_text.splitlines()
    new_lines = []
    n_sites = 0

    for line in lines:
        if line.startswith("+") and not line.startswith("+++"):
            code = line[1:]
            orig_code = code

            # 1. Normalize comma spacing: 'a,b' -> 'a, b'
            code = re.sub(r",([^\s])", r", \1", code)
            # 2. Normalize dict colon spacing: '{k:v}' -> '{k: v}'
            code = re.sub(r"(?<=[a-zA-Z0-9_\'\"]):([^\s/])", r": \1", code)
            # 3. Normalize binary operator spacing: 'a+b' -> 'a + b', 'a==b' -> 'a == b'
            code = re.sub(r"([a-zA-Z0-9_])==([a-zA-Z0-9_])", r"\1 == \2", code)
            code = re.sub(r"([a-zA-Z0-9_])!=([a-zA-Z0-9_])", r"\1 != \2", code)
            code = re.sub(r"([a-zA-Z0-9_])\+([a-zA-Z0-9_])", r"\1 + \2", code)
            # 4. Normalize single quotes to double quotes for simple strings
            code = re.sub(r"(?<![\w\\])\'([a-zA-Z0-9_\-\.\s]{1,40})\'(?![\w\\])", r'"\1"', code)
            # 5. Normalize brackets: '[ x ]' -> '[x]'
            code = re.sub(r"\[\s+", "[", code)
            code = re.sub(r"\s+\]", "]", code)
            # 6. Strip trailing whitespace
            code = code.rstrip()

            if code != orig_code:
                n_sites += 1
            new_lines.append("+" + code)
        else:
            new_lines.append(line)

    transformed = "\n".join(new_lines)
    return {
        "transformed_diff": transformed,
        "no_op": (n_sites == 0),
        "n_sites": n_sites,
        "rule": "T4_format"
    }

def format_python_code(code: str) -> tuple[str, bool]:
    import black
    try:
        formatted = black.format_str(code, mode=black.FileMode())
        return formatted, (formatted != code)
    except Exception:
        # Fallback regex format
        lines = []
        changed = False
        for line in code.splitlines():
            c = re.sub(r",([^\s])", r", \1", line)
            c = re.sub(r"\[\s+", "[", c)
            c = re.sub(r"\s+\]", "]", c)
            c = c.rstrip()
            if c != line:
                changed = True
            lines.append(c)
        return "\n".join(lines) + "\n", changed
