"""
t2_hints.py — Type Annotation Injection Transformation (T2)
Injects explicit Python type hints only where types are 100% certain from literals.
"""

import re

def apply_t2_to_diff(diff_text: str) -> dict:
    lines = diff_text.splitlines()
    new_lines = []
    n_sites = 0

    for line in lines:
        if line.startswith("+") and not line.startswith("+++"):
            code = line[1:]
            modified = False

            # 1. Integer literal assignment: x = 123 -> x: int = 123
            m_int = re.match(r"^(\s*)([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(\d+)(\s*#.*)?$", code)
            if m_int:
                indent, name, val, comment = m_int.groups()
                comment_str = comment if comment else ""
                code = f"{indent}{name}: int = {val}{comment_str}"
                modified = True
                n_sites += 1

            # 2. Boolean literal assignment: flag = True -> flag: bool = True
            if not modified:
                m_bool = re.match(r"^(\s*)([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(True|False)(\s*#.*)?$", code)
                if m_bool:
                    indent, name, val, comment = m_bool.groups()
                    comment_str = comment if comment else ""
                    code = f"{indent}{name}: bool = {val}{comment_str}"
                    modified = True
                    n_sites += 1

            # 3. String literal assignment: name = "foo" -> name: str = "foo"
            if not modified:
                m_str = re.match(r"^(\s*)([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(\"[^\"]*\"|'[^']*')(\s*#.*)?$", code)
                if m_str:
                    indent, name, val, comment = m_str.groups()
                    comment_str = comment if comment else ""
                    code = f"{indent}{name}: str = {val}{comment_str}"
                    modified = True
                    n_sites += 1

            # 4. Function parameter default literal: def f(x=5) -> def f(x: int = 5)
            if not modified and "def " in code:
                sub_code, count = re.subn(r"(\b[a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(\d+)", r"\1: int = \2", code)
                if count > 0:
                    code = sub_code
                    n_sites += count
                    modified = True

            new_lines.append("+" + code)
        else:
            new_lines.append(line)

    transformed = "\n".join(new_lines)
    return {
        "transformed_diff": transformed,
        "no_op": (n_sites == 0),
        "n_sites": n_sites,
        "rule": "T2_type_hints"
    }

def inject_type_hints(code: str) -> tuple[str, int]:
    sites = 0
    new_code = code

    # Function parameter defaults
    new_code, c1 = re.subn(r"(\b[a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(\d+)", r"\1: int = \2", new_code)
    sites += c1
    new_code, c2 = re.subn(r"(\b[a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(True|False)", r"\1: bool = \2", new_code)
    sites += c2

    # Return -> None if no return in def
    if "def " in new_code and "return " not in new_code:
        new_code, c3 = re.subn(r"(def\s+[a-zA-Z_][a-zA-Z0-9_]*\s*\([^)]*\))\s*:", r"\1 -> None:", new_code)
        sites += c3

    return new_code, sites
