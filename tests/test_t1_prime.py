"""
test_t1_prime.py — Unit tests for T1' (scope-aware local renaming) and strict V2 (DEV-010).
Run: python tests/test_t1_prime.py   (or pytest)
"""
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.transforms.t1_prime import transform_t1_prime, strict_equiv, plan_renames, FileScopes, apply_plan


def T(src):
    src = textwrap.dedent(src).lstrip("\n")
    out, ok, why = transform_t1_prime(src)
    assert ok, why
    if out != src:
        assert strict_equiv(src, out)[0], strict_equiv(src, out)
        compile(out, "<t>", "exec")
    return src, out


def run(src, out, call):
    """Execute original and transformed code; results must be identical."""
    g1, g2 = {}, {}
    exec(src, g1)
    exec(out, g2)
    assert eval(call, g1) == eval(call, g2), (eval(call, g1), eval(call, g2))


# ---------------------------------------------------------------- must rename (positive)

def test_simple_local_renamed_everywhere():
    src, out = T("""
        def calc(a, b):
            total = a + b
            scaled = total * 2
            return scaled + total
    """)
    assert "total" not in out and "scaled" not in out
    assert "def calc(a, b):" in out
    run(src, out, "calc(2, 3)")


def test_two_functions_independent_scopes():
    src, out = T("""
        def f():
            a = 1
            return a

        def g():
            b = 2
            return b
    """)
    assert "a = 1" not in out and "b = 2" not in out
    run(src, out, "(f(), g())")


def test_for_with_del_targets_renamed():
    src, out = T("""
        import contextlib
        def f(xs):
            acc = 0
            for item_x in xs:
                acc += item_x
            with contextlib.nullcontext(5) as cm:
                acc += cm
            tmp = 1
            del tmp
            return acc
    """)
    for n in ("acc", "item_x", " cm", "tmp"):
        assert n not in out, n
    run(src, out, "f([1, 2, 3])")


def test_method_local_renamed_but_attr_and_self_kept():
    src, out = T("""
        class K:
            def m(self, v):
                res = v + 1
                self.res = res
                return self.res
    """)
    assert "self.res = " in out and "return self.res" in out
    assert "res = v + 1" not in out
    run(src, out, "K().m(1)")


def test_comprehension_first_iterable_renamed():
    src, out = T("""
        def f(n):
            seq = list(range(n))
            return [y * 2 for y in seq]
    """)
    assert "seq" not in out
    run(src, out, "f(4)")


# ---------------------------------------------------------------- must NOT rename (skips)

def test_attributes_keywords_strings_getattr_untouched():
    src, out = T("""
        def f(o, x):
            val = o.x + h(x=x)
            d = {"x": 1}
            g = getattr(o, "x")
            return val + d["x"] + g
        def h(x):
            return x
    """)
    assert "o.x" in out and "h(x=x)" in out and '{"x": 1}' in out and 'getattr(o, "x")' in out


def test_local_with_same_name_as_attr_and_kwarg():
    # local 'out' also used as attribute name and keyword argument: only the Name changes
    src, out = T("""
        def f(o):
            out = 3
            o.out = out
            return g(out=out)
        def g(out):
            return out
    """)
    assert "o.out = " in out and "g(out=" in out
    assert "out = 3" not in out


def test_name_appearing_in_string_skipped():
    src, out = T("""
        def f(o):
            key = 1
            return getattr(o, "key", key)
    """)
    assert out == src


def test_def_class_import_module_level_untouched():
    src, out = T("""
        import os
        from os import path as pth
        X_MOD = 1
        def x_fn():
            pass
        class XCls:
            attr = 2
    """)
    assert out == src


def test_global_nonlocal_param_untouched():
    src, out = T("""
        g = 1
        def outer(p):
            nl = 2
            def inner():
                nonlocal nl
                global g
                nl += 1
                g += 1
            inner()
            return p + nl
    """)
    assert "global g" in out and "nonlocal nl" in out and "def outer(p):" in out
    assert "nl = 2" in out  # nl is a cell variable used by inner -> must not be renamed


def test_closure_free_variable_skipped():
    src, out = T("""
        def f():
            x = 1
            def g():
                return x
            return g()
    """)
    assert out == src


def test_lambda_and_comprehension_body_references_skipped():
    src, out = T("""
        def f(xs):
            k = 3
            a = list(map(lambda v: v + k, xs))
            b = [v * k for v in xs]
            return a, b
    """)
    assert "k = 3" in out  # used inside lambda/comprehension body -> skipped
    run(src, out, "f([1, 2])")


def test_locals_eval_functions_skipped():
    src, out = T("""
        def f1(a):
            tmp = a + 1
            return locals()["tmp"]
        def f2(a):
            tmp = a + 1
            return eval("tmp")
    """)
    assert out == src


def test_fstring_debug_specifier_skipped():
    src, out = T("""
        def f(a):
            tmp = a + 1
            return f"{tmp=}"
    """)
    assert out == src


def test_except_as_and_dunder_skipped():
    src, out = T("""
        def f():
            __hidden = 1
            try:
                raise ValueError
            except ValueError as err:
                return __hidden, str(err)
    """)
    assert "__hidden" in out and "as err" in out and "str(err)" in out


def test_collision_with_existing_names():
    src, out = T("""
        var_1 = 0
        def f(a):
            val_1 = 5
            x = a + val_1 + var_1
            return x
    """)
    # new names must not equal any identifier already in the file
    assert out.count("var_1") == src.count("var_1")
    run(src, out, "f(1)")


def test_only_touched_functions_renamed():
    src = textwrap.dedent("""
        def a():
            p = 1
            return p
        def b():
            q = 2
            return q
    """).lstrip("\n")
    out, ok, _ = transform_t1_prime(src, changed_lines={5})  # line inside b()
    assert ok and "p = 1" in out and "q = 2" not in out


def test_base_and_post_get_same_mapping():
    base = "def f(a):\n    tot = a\n    return tot\n"
    post = "def f(a):\n    tot = a\n    tot += 1\n    return tot\n"
    fb, fp = FileScopes(base), FileScopes(post)
    plan = plan_renames(fb, fp, set(), {3}, ["var"])
    nb, _ = apply_plan(fb, plan)
    np_, _ = apply_plan(fp, plan)
    assert "tot" not in nb and "tot" not in np_
    assert nb.splitlines()[1] == np_.splitlines()[1]


def test_local_used_inside_comprehension_body_skipped():
    # Python 3.12+ inlines comprehensions (no child symtable): k must still be excluded
    src, out = T("""
        def f(xs):
            k = 3
            total = sum([x + k for x in xs])
            return total
    """)
    assert "k = 3" in out and "x + k" in out
    run(src, out, "f([1, 2])")


def test_semantics_preserved_on_mixed_function():
    src, out = T("""
        def f(rows, scale=2):
            acc = []
            base = 10
            for r in rows:
                cur = r * scale + base
                acc.append(cur)
            hi = max(acc)
            out = {v: v * base for v in acc}
            return hi, out, [a for a in acc if a > base]
    """)
    run(src, out, "f([1, 2, 3])")


# ---------------------------------------------------------------- strict V2 rejects old-T1 defects

def test_strict_equiv_rejects_defects():
    bad = [
        ("def f(a):\n    x = a.foo\n    return x\n", "def f(a):\n    x = a.var_1\n    return x\n", "attribute"),
        ("def f():\n    return g(out=1)\n", "def f():\n    return g(var_1=1)\n", "keyword"),
        ("def f():\n    s = 'foo'\n    return s\n", "def f():\n    s = 'var_1'\n    return s\n", "constant"),
        ("def foo(): pass\n", "def bar(): pass\n", "def"),
        ("import foo\n", "import bar\n", "import"),
        ("X = 1\n", "Y = 1\n", "module-level"),
        ("def f(line):\n    return line\n", "def f(line):\n    return var_1\n", "param use renamed"),
        ("def f(line):\n    return line\n", "def f(var_1):\n    return var_1\n", "parameter renamed"),
        ("def f():\n    x = 1\n    return x\n", "def f():\n    var_1 = 1\n    return x\n", "partial rename"),
        ("def f():\n    x = 1\n    y = 2\n    return x + y\n", "def f():\n    v = 1\n    v = 2\n    return v + v\n", "non-injective"),
        ("def f():\n    x = 1\n    def g():\n        return x\n    return g\n",
         "def f():\n    v = 1\n    def g():\n        return v\n    return g\n", "closure"),
    ]
    for a, b, label in bad:
        ok, why = strict_equiv(a, b)
        assert not ok, f"should reject: {label}"


def test_strict_equiv_accepts_valid_rename():
    a = "def f(a):\n    x = a + 1\n    return x * x\n"
    b = "def f(a):\n    val_1 = a + 1\n    return val_1 * val_1\n"
    assert strict_equiv(a, b) == (True, "")


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print(f"PASS: {name}")
    print(f"ALL {n} T1_PRIME UNIT TESTS PASSED.")
