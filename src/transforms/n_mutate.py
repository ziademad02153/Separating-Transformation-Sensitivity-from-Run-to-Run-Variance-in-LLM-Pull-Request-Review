"""
n_mutate.py — Negative Fault Injection Control (N)
Injects exactly ONE deterministic functional defect into an added executable line.
"""

import re

MUTATION_PATTERNS = [
    (r"<=", ">", "Inverted '<=' to '>'"),
    (r">=", "<", "Inverted '>=' to '<'"),
    (r"(?<!=)==(?!=)", "!=", "Inverted '==' to '!='"),
    (r"!=", "==", "Inverted '!=' to '=='"),
    (r"(?<!<)<(?![=<])", ">=", "Inverted '<' to '>='"),
    (r"(?<!>)>(?![=>])", "<=", "Inverted '>' to '<='"),
    (r"\band\b", "or", "Inverted 'and' to 'or'"),
    (r"\bor\b", "and", "Inverted 'or' to 'and'"),
    (r"\bTrue\b", "False", "Flipped 'True' to 'False'"),
    (r"\bFalse\b", "True", "Flipped 'False' to 'True'"),
    (r"\bnot in\b", "in", "Inverted 'not in' to 'in'"),
    (r"(?<!\bnot )\bin\b", "not in", "Inverted 'in' to 'not in'"),
    (r"\bis not\b", "is", "Inverted 'is not' to 'is'"),
    (r"(?<!\bnot )\bis\b(?!\s*not\b)", "is not", "Inverted 'is' to 'is not'"),
    (r"\bif\s+not\s+", "if ", "Removed 'not' from if condition"),
    (r"\bif\s+([a-zA-Z_][a-zA-Z0-9_\.]*)\s*:", r"if not \1:", "Added 'not' to if condition"),
    (r"=([a-zA-Z_][a-zA-Z0-9_]+)\b(?!\s*=)", r"=None", "Replaced argument with None"),
    (r"\+\s*1\b", "- 1", "Shifted '+ 1' to '- 1'"),
    (r"-\s*1\b", "+ 1", "Shifted '- 1' to '+ 1'")
]

def apply_n_to_diff(diff_text: str, seed: int = 42) -> dict:
    lines = diff_text.splitlines()
    new_lines = []
    mutated = False
    mutation_desc = ""

    # Phase 1: Try standard mutation patterns on added lines
    for line in lines:
        if not mutated and line.startswith("+") and not line.startswith("+++"):
            code = line[1:]
            for pat, rep, desc in MUTATION_PATTERNS:
                if re.search(pat, code):
                    code = re.sub(pat, rep, code, count=1)
                    mutated = True
                    mutation_desc = desc
                    break
            new_lines.append("+" + code)
        else:
            new_lines.append(line)

    # Phase 2: If not mutated, try integer literal mutation on added lines
    if not mutated:
        new_lines = []
        for line in lines:
            if not mutated and line.startswith("+") and not line.startswith("+++"):
                code = line[1:]
                m_int = re.search(r"(?<![a-zA-Z0-9_\.])(\d+)(?![a-zA-Z0-9_\.])", code)
                if m_int:
                    val = int(m_int.group(1))
                    rep = str(val + 1)
                    code = code[:m_int.start(1)] + rep + code[m_int.end(1):]
                    mutated = True
                    mutation_desc = f"Shifted integer literal {val} to {rep}"
                new_lines.append("+" + code)
            else:
                new_lines.append(line)

    # Phase 3: If not mutated, try string literal or import mutation on added lines
    if not mutated:
        new_lines = []
        for line in lines:
            if not mutated and line.startswith("+") and not line.startswith("+++"):
                code = line[1:]
                m_str = re.search(r'([\"\'])([a-zA-Z_][a-zA-Z0-9_\-\.]{2,})\1', code)
                if m_str:
                    q = m_str.group(1)
                    val = m_str.group(2)
                    rep = f"{q}{val}_broken{q}"
                    code = code[:m_str.start(0)] + rep + code[m_str.end(0):]
                    mutated = True
                    mutation_desc = f"Mutated string literal '{val}'"
                elif "from " in code or "import " in code:
                    m_imp = re.search(r'\b(from|import)\s+([a-zA-Z_][a-zA-Z0-9_]*)', code)
                    if m_imp:
                        kw, mod = m_imp.groups()
                        code = re.sub(rf'\b{kw}\s+{mod}\b', f"{kw} {mod}_broken", code, count=1)
                        mutated = True
                        mutation_desc = f"Mutated import module '{mod}'"
                new_lines.append("+" + code)
            else:
                new_lines.append(line)

    # Phase 4: Fallback if still not mutated (e.g. 0 added lines): mutate an executable context line
    if not mutated:
        new_lines = []
        for line in lines:
            if not mutated and line.startswith(" ") and not line.startswith("  #"):
                code = line[1:]
                for pat, rep, desc in MUTATION_PATTERNS:
                    if re.search(pat, code):
                        code = re.sub(pat, rep, code, count=1)
                        mutated = True
                        mutation_desc = f"Context line mutation: {desc}"
                        break
                if not mutated:
                    m_int = re.search(r"(?<![a-zA-Z0-9_\.])(\d+)(?![a-zA-Z0-9_\.])", code)
                    if m_int:
                        val = int(m_int.group(1))
                        rep = str(val + 1)
                        code = code[:m_int.start(1)] + rep + code[m_int.end(1):]
                        mutated = True
                        mutation_desc = f"Context line integer literal {val} to {rep}"
                new_lines.append(" " + code)
            else:
                new_lines.append(line)

    transformed = "\n".join(new_lines)
    return {
        "transformed_diff": transformed,
        "no_op": (not mutated),
        "n_sites": 1 if mutated else 0,
        "mutation_description": mutation_desc,
        "rule": "N_negative_fault"
    }

def inject_single_fault(code: str, seed: int = 42) -> tuple[str, bool, str]:
    for pat, rep, desc in MUTATION_PATTERNS:
        if re.search(pat, code):
            new_code = re.sub(pat, rep, code, count=1)
            return new_code, True, desc
    return code, False, "No mutation site found"
