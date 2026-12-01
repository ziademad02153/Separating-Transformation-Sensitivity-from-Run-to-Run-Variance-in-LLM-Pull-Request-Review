"""
test_transforms.py — Unit Tests for Transformations and Verification Gates (PLAN.md Section 18.1)
"""

import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.transforms.t0_identity import apply_t0
from src.transforms.t1_rename import rename_local_variables
from src.transforms.t2_hints import inject_type_hints
from src.transforms.t3_comments import strip_comments_from_source
from src.transforms.t4_format import format_python_code
from src.transforms.n_mutate import inject_single_fault
from src.transforms.verify import verify_v1_syntax, verify_v2_ast

def test_t0_identity():
    sample_diff = "--- a/foo.py\n+++ b/foo.py\n@@ -1,3 +1,3 @@\n-def f(): pass\n+def f(): return 1\n"
    res = apply_t0(sample_diff)
    assert res["transformed_diff"] == sample_diff
    assert res["no_op"] is False
    v1_ok, msg1 = verify_v1_syntax("def f(): return 1")
    assert v1_ok
    v2_ok, msg2 = verify_v2_ast(sample_diff, res["transformed_diff"], "T0")
    assert v2_ok
    print("[PASS] test_t0_identity")

def test_t1_safety_and_renaming():
    code = """def calc(param1, kw_param=10):
    global_var = 1
    local_val = param1 * kw_param
    out = local_val + 5
    return out
"""
    new_code, sites = rename_local_variables(code)
    assert sites > 0
    assert "param1" in new_code, "Parameter MUST NOT be renamed"
    assert "kw_param" in new_code, "Keyword parameter MUST NOT be renamed"
    # AST verification
    v1_ok, _ = verify_v1_syntax(new_code)
    assert v1_ok
    v2_ok, msg = verify_v2_ast(code, new_code, "T1")
    assert v2_ok, f"T1 AST Equivalence failed: {msg}"
    print("[PASS] test_t1_safety_and_renaming")

def test_t1_unsafe_eval_skip():
    code = """def unsafe_func(x):
    y = x + 1
    eval('y')
    return y
"""
    new_code, sites = rename_local_variables(code)
    assert sites == 0, "Function with eval MUST NOT be renamed"
    assert new_code == code
    print("[PASS] test_t1_unsafe_eval_skip")

def test_t2_type_hints():
    code = """def process(item, count=5, active=True):
    res = item * count
    if active:
        print(res)
"""
    new_code, sites = inject_type_hints(code)
    assert sites > 0
    assert "count: int=5" in new_code or "count: int = 5" in new_code
    assert "active: bool=True" in new_code or "active: bool = True" in new_code
    assert "-> None" in new_code
    # AST verification
    v1_ok, _ = verify_v1_syntax(new_code)
    assert v1_ok
    v2_ok, msg = verify_v2_ast(code, new_code, "T2")
    assert v2_ok, f"T2 AST Equivalence failed: {msg}"
    print("[PASS] test_t2_type_hints")

def test_t3_comment_stripping():
    code = """def run():
    # regular comment to be removed
    msg = '# not a comment' # inline comment
    # noqa
    return msg # type: str
"""
    new_code, n_removed = strip_comments_from_source(code)
    assert n_removed >= 2
    assert "# not a comment" in new_code, "Comment marker in string literal must be preserved"
    assert "# noqa" in new_code, "Directive # noqa must be preserved"
    assert "# type: str" in new_code, "Directive # type: must be preserved"
    # AST verification
    v1_ok, _ = verify_v1_syntax(new_code)
    assert v1_ok
    v2_ok, msg = verify_v2_ast(code, new_code, "T3")
    assert v2_ok, f"T3 AST Equivalence failed: {msg}"
    print("[PASS] test_t3_comment_stripping")

def test_t4_black_formatting():
    code = """def badly_formatted( a,b = 2 ):
    x=[ 1,2,  3 ]
    return { 'a':a,'b':b,'x':x }
"""
    new_code, changed = format_python_code(code)
    assert changed
    v1_ok, _ = verify_v1_syntax(new_code)
    assert v1_ok
    v2_ok, msg = verify_v2_ast(code, new_code, "T4")
    assert v2_ok, f"T4 AST Equivalence failed: {msg}"
    print("[PASS] test_t4_black_formatting")

def test_n_negative_fault():
    code = """def validate(val):
    if val >= 10:
        return True
    return False
"""
    new_code, success, desc = inject_single_fault(code, seed=42)
    assert success
    assert "val < 10" in new_code, "Comparison operator must be inverted"
    # V2 verification: AST MUST be different
    v1_ok, _ = verify_v1_syntax(new_code)
    assert v1_ok
    v2_ok, msg = verify_v2_ast(code, new_code, "N")
    assert v2_ok, f"N Mutation verification failed: {msg}"
    print("[PASS] test_n_negative_fault")

if __name__ == "__main__":
    print("Running Transformation & Verification Unit Tests...")
    test_t0_identity()
    test_t1_safety_and_renaming()
    test_t1_unsafe_eval_skip()
    test_t2_type_hints()
    test_t3_comment_stripping()
    test_t4_black_formatting()
    test_n_negative_fault()
    print("ALL UNIT TESTS PASSED SUCCESSFULLY! (100% compliance with Section 18.1)")
