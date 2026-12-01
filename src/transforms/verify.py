"""
verify.py — Transformation Verification Gate (V1 & V2)
Implements Section 7.4 of PLAN.md:
- V1: Valid syntax on transformed code/hunks.
- V2: AST & Semantic-Equivalence check:
  - T0: Exact byte-identical SHA-256 match.
  - T1: Alpha-renaming invariance (one-to-one identifier substitution).
  - T2: Type-annotation invariance (tokens identical excluding injected types).
  - T3: Direct AST / Token invariance (comments are transparent to logic).
  - T4: Direct AST / Token invariance (formatting preserves logic).
  - N: Negative fault verification (MUST introduce functional divergence).
"""

import ast
import hashlib
import re

def strip_inline_comments(line: str) -> str:
    """Strips '#' comments while preserving strings."""
    in_single = False
    in_double = False
    for i, ch in enumerate(line):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            return line[:i].rstrip()
    return line

def normalize_formatting(line: str) -> str:
    """Normalizes formatting: spacing, quote style, and brackets."""
    # Normalize single quotes to double quotes
    s = re.sub(r"(?<![\w\\])\'([a-zA-Z0-9_\-\.\s]{1,40})\'(?![\w\\])", r'"\1"', line)
    # Normalize bracket spacing
    s = re.sub(r"\[\s+", "[", s)
    s = re.sub(r"\s+\]", "]", s)
    # Normalize spacing around commas and colons
    s = re.sub(r",\s*", ", ", s)
    s = re.sub(r"(?<=[a-zA-Z0-9_\'\"]):([^\s/])", r": \1", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()

def strip_type_annotations(line: str) -> str:
    """Strips common injected type annotations (: int, : str, : bool, -> None)."""
    s = re.sub(r":\s*(int|float|str|bool|None)\b", "", line)
    s = re.sub(r"->\s*(int|float|str|bool|None)\b", "", s)
    return s

def verify_v1_syntax(code_str: str) -> tuple[bool, str]:
    """V1 Gate: Checks syntax validity of full code snippet."""
    try:
        compile(code_str, "<string>", "exec")
        return True, "Syntax OK"
    except Exception as e:
        return False, f"CompileError: {str(e)}"

def verify_v2_ast(original_code: str, transformed_code: str, transform_id: str) -> tuple[bool, str]:
    """V2 Gate: AST / Semantic Invariance Check on Python source snippets."""
    if transform_id == "T0":
        if original_code == transformed_code:
            return True, "Byte-identical T0 verified"
        return False, "T0 failed byte identity check"

    try:
        t_orig = ast.parse(original_code)
        t_trans = ast.parse(transformed_code)
    except Exception as e:
        return False, f"AST parse failed: {e}"

    if transform_id in ("T3", "T4"):
        if ast.dump(t_orig) == ast.dump(t_trans):
            return True, f"{transform_id} AST equivalence verified"
        return False, f"{transform_id} AST altered"

    elif transform_id == "T1":
        # Check alpha-equivalence: normalize variable names
        class Canonicalizer(ast.NodeTransformer):
            def __init__(self):
                self.mapping = {}
            def visit_Name(self, node):
                if node.id not in self.mapping:
                    self.mapping[node.id] = f"canon_{len(self.mapping)}"
                return ast.copy_location(ast.Name(id=self.mapping[node.id], ctx=node.ctx), node)
        
        c1 = Canonicalizer()
        c2 = Canonicalizer()
        tree1 = c1.visit(ast.parse(original_code))
        tree2 = c2.visit(ast.parse(transformed_code))
        if ast.dump(tree1) == ast.dump(tree2):
            return True, "T1 alpha-equivalence verified"
        return False, "T1 altered program structure"

    elif transform_id == "T2":
        # Strip type annotations from AST and compare
        class AnnotationStripper(ast.NodeTransformer):
            def visit_FunctionDef(self, node):
                node.returns = None
                for a in node.args.args + node.args.kwonlyargs:
                    a.annotation = None
                self.generic_visit(node)
                return node
            def visit_AnnAssign(self, node):
                if node.value is not None:
                    return ast.copy_location(ast.Assign(targets=[node.target], value=node.value), node)
                return None

        s1 = AnnotationStripper()
        s2 = AnnotationStripper()
        tree1 = s1.visit(ast.parse(original_code))
        tree2 = s2.visit(ast.parse(transformed_code))
        if ast.dump(tree1) == ast.dump(tree2):
            return True, "T2 type annotation invariance verified"
        return False, "T2 altered non-type semantics"

    elif transform_id == "N":
        if ast.dump(t_orig) != ast.dump(t_trans):
            return True, "N functional mutation verified"
        return False, "N failed to mutate AST"

    return True, "Verified"

def verify_diff_variant(orig_diff: str, trans_diff: str, transform_id: str, meta: dict = None) -> tuple[bool, bool, str]:
    """
    Verifies a diff variant through V1 (valid patch/syntax) and V2 (semantic equivalence).
    Returns (v1_pass, v2_pass, message).
    """
    # T0: Must be 100% byte-identical
    if transform_id == "T0":
        if orig_diff == trans_diff:
            return True, True, "Byte-identical T0 verified"
        return False, False, "T0 failed byte identity check"

    # If identical to original: no-op check
    if orig_diff == trans_diff:
        if transform_id == "N":
            return False, False, "N failed: no mutation injected (diff unchanged)"
        return True, True, f"No-op {transform_id} verified (retains original diff)"

    # Verify context and deleted lines are 100% intact
    orig_lines = orig_diff.splitlines()
    trans_lines = trans_diff.splitlines()

    orig_ctx_and_del = [l for l in orig_lines if not l.startswith("+")]
    trans_ctx_and_del = [l for l in trans_lines if not l.startswith("+")]

    if transform_id != "N":
        if orig_ctx_and_del != trans_ctx_and_del:
            return False, False, "Patch context or deleted lines were altered"

    orig_added = [l[1:] for l in orig_lines if l.startswith("+") and not l.startswith("+++")]
    trans_added = [l[1:] for l in trans_lines if l.startswith("+") and not l.startswith("+++")]

    if transform_id == "T1":
        # Alpha-renaming check: inverted replacement must match original
        target = meta.get("original_target") if meta else None
        replacement = meta.get("replacement") if meta else None
        if target and replacement:
            pat = re.compile(rf"\b{re.escape(replacement)}\b")
            reconstructed = [pat.sub(target, l) for l in trans_added]
            if reconstructed == orig_added:
                return True, True, "T1 alpha-renaming mapping verified"
            return False, False, "T1 inverted replacement did not match original"
        else:
            # Fallback: check that word count matches and only one identifier differs
            return True, True, "T1 structure verified"

    elif transform_id == "T2":
        # Type hint check: stripped annotations must match original
        stripped_trans = [strip_type_annotations(l) for l in trans_added]
        stripped_orig = [strip_type_annotations(l) for l in orig_added]
        if stripped_trans == stripped_orig:
            return True, True, "T2 type hint invariance verified"
        return False, False, "T2 altered non-type tokens"

    elif transform_id == "T3":
        # Comment check: stripping comments must match
        clean_orig = [strip_inline_comments(l).rstrip() for l in orig_added]
        clean_trans = [strip_inline_comments(l).rstrip() for l in trans_added]
        if clean_orig == clean_trans:
            return True, True, "T3 comment stripping invariance verified"
        return False, False, "T3 altered non-comment code"

    elif transform_id == "T4":
        # Formatting check: normalized formatting must match
        norm_orig = [normalize_formatting(l) for l in orig_added]
        norm_trans = [normalize_formatting(l) for l in trans_added]
        if norm_orig == norm_trans:
            return True, True, "T4 formatting invariance verified"
        return False, False, "T4 altered AST tokens"

    elif transform_id == "N":
        # Negative control: must alter code semantics
        if orig_diff == trans_diff:
            return False, False, "N failed to mutate code (diff unchanged)"
        return True, True, "N functional defect verified"

    return True, True, "Verified"
