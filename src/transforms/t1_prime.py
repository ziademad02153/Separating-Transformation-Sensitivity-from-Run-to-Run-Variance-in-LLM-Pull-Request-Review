"""
t1_prime.py — T1' scope-aware local-variable renaming + strict V2 checker (DEV-010).

Works on FULL Python files (base file at base_commit and post-PR file), never on diff fragments.
The same rename mapping is applied to the same function in the base and the post file, so a
diff projected from the renamed pair has exactly the same hunks/lines as the original diff,
differing only in renamed local identifiers.

Eligibility of a local name inside function F (PLAN 7.2 safety rules):
  - symtable: local and assigned in F; not parameter / global / nonlocal / imported / free
  - not referenced in any nested scope of F (nested def, lambda, class, comprehension)
  - F does not call locals()/vars()/globals()/eval()/exec() (whole function skipped)
  - name not bound via except-as / match patterns (no Name node to rename safely)
  - name does not appear as a word inside any string constant in F (covers getattr(o, "x"),
    d["x"], locals()["x"], and f-string {x=} which produces the constant "x=")
  - name does not start with "__" and is not a builtin
New names: wordlist word + numeric suffix (PLAN 7.2), never colliding with any identifier
in the base or post file, builtins, or keywords.
"""

from __future__ import annotations

import ast
import builtins
import io
import keyword
import re
import symtable
import tokenize
from pathlib import Path
from typing import Optional

BUILTIN_NAMES = set(dir(builtins))
FORBIDDEN_CALLS = {"locals", "vars", "globals", "eval", "exec"}
_SCOPE_NODES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef,
                ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
_FUNC_NODES = (ast.FunctionDef, ast.AsyncFunctionDef)


def load_wordlist(path: Path = Path(__file__).resolve().parents[2] / "config" / "transform_wordlist.txt") -> list[str]:
    words = [w.strip() for w in path.read_text(encoding="utf-8").splitlines()
             if w.strip() and not w.strip().startswith("#")]
    if not words:
        raise ValueError(f"empty wordlist: {path}")
    return words


# ----------------------------------------------------------------------------- helpers

def split_lines(src: str) -> list[str]:
    """Split keeping line endings, using exactly the line breaks Python's tokenizer counts."""
    return re.findall(r"[^\r\n]*(?:\r\n|\n|\r)|[^\r\n]+$", src)


def file_identifiers(src: str) -> set[str]:
    out = set()
    try:
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type == tokenize.NAME:
                out.add(tok.string)
    except (tokenize.TokenError, IndentationError, SyntaxError):
        out |= set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", src))
    return out


def _function_index(tree: ast.Module) -> dict[str, ast.AST]:
    """qualname -> FunctionDef node (classes and functions in the path; nested funcs as f.<locals>.g)."""
    idx: dict[str, ast.AST] = {}

    def rec(node, prefix):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, _FUNC_NODES):
                q = f"{prefix}{ch.name}"
                idx.setdefault(q, ch)          # first definition wins (redefinitions are rare)
                rec(ch, q + ".<locals>.")
            elif isinstance(ch, ast.ClassDef):
                rec(ch, f"{prefix}{ch.name}.")
            else:
                rec(ch, prefix)
    rec(tree, "")
    return idx


def _symtable_index(src: str) -> dict[tuple[str, int], symtable.SymbolTable]:
    idx = {}

    def rec(t):
        for c in t.get_children():
            if c.get_type() == "function":
                idx.setdefault((c.get_name(), c.get_lineno()), c)
            rec(c)
    rec(symtable.symtable(src, "<t1p>", "exec"))
    return idx


def _all_child_identifiers(t: symtable.SymbolTable) -> set[str]:
    out = set()
    for c in t.get_children():
        out |= set(c.get_identifiers())
        out |= _all_child_identifiers(c)
    return out


def _own_nodes(fn: ast.AST):
    """Nodes in F's own scope: body + decorators/defaults excluded; stops at nested scopes."""
    stack = list(fn.body)
    while stack:
        n = stack.pop()
        yield n
        if isinstance(n, _SCOPE_NODES):
            # nested scope: its decorators/defaults/first-iterable evaluate in F, body does not.
            if isinstance(n, _FUNC_NODES + (ast.Lambda,)):
                stack.extend(n.args.defaults + [d for d in n.args.kw_defaults if d is not None])
                if not isinstance(n, ast.Lambda):
                    stack.extend(n.decorator_list)
            elif isinstance(n, ast.ClassDef):
                stack.extend(n.bases + [k.value for k in n.keywords] + n.decorator_list)
            else:
                stack.append(n.generators[0].iter)
            continue
        stack.extend(ast.iter_child_nodes(n))


def _nested_scope_names(fn: ast.AST) -> set[str]:
    """
    Names appearing in nested scopes of F that do NOT evaluate in F itself: comprehension bodies
    (Python 3.12+ inlines comprehensions, so symtable no longer exposes them as child tables),
    lambda bodies, nested def/class bodies. Any such name is excluded from renaming.
    """
    out = set()
    own = {id(n) for n in _own_nodes(fn)}
    for n in ast.walk(fn):
        if isinstance(n, ast.Name) and id(n) not in own:
            out.add(n.id)
    return out


def function_eligible_names(fn: ast.AST, table: symtable.SymbolTable) -> tuple[set[str], set[str]]:
    """Return (eligible, present) local names of function F."""
    present = set(table.get_identifiers())
    for n in ast.walk(fn):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FORBIDDEN_CALLS:
            return set(), present
    child_ids = _all_child_identifiers(table) | _nested_scope_names(fn)
    banned = set()
    strings = []
    for n in ast.walk(fn):
        if isinstance(n, ast.ExceptHandler) and n.name:
            banned.add(n.name)
        elif isinstance(n, _FUNC_NODES + (ast.ClassDef,)) and n is not fn:
            banned.add(n.name)                   # nested def/class name: bound without a Name node
        elif isinstance(n, ast.alias):
            banned.add((n.asname or n.name).split(".")[0])
        elif isinstance(n, (ast.MatchAs, ast.MatchStar)) and n.name:
            banned.add(n.name)
        elif isinstance(n, ast.MatchMapping) and n.rest:
            banned.add(n.rest)
        elif isinstance(n, ast.Constant) and isinstance(n.value, (str, bytes)):
            v = n.value.decode("latin-1") if isinstance(n.value, bytes) else n.value
            strings.append(v)
    joined = "\n".join(strings)
    elig = set()
    for s in table.get_symbols():
        name = s.get_name()
        if not (s.is_local() and s.is_assigned()):
            continue
        if (s.is_parameter() or s.is_global() or s.is_nonlocal() or s.is_imported() or s.is_free()
                or s.is_namespace()):
            continue
        if name.startswith("__") or name in BUILTIN_NAMES or keyword.iskeyword(name):
            continue
        if name in child_ids or name in banned:
            continue
        if re.search(rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])", joined):
            continue
        elig.add(name)
    return elig, present


class FileScopes:
    """Parsed view of one file: qualname -> (node, symtable, eligible, present)."""

    def __init__(self, src: str):
        self.src = src
        self.tree = ast.parse(src)
        st_idx = _symtable_index(src)
        self.funcs = {}
        for q, node in _function_index(self.tree).items():
            t = st_idx.get((node.name, node.lineno))
            if t is None:
                continue
            elig, present = function_eligible_names(node, t)
            self.funcs[q] = (node, t, elig, present)


# ----------------------------------------------------------------------------- planning

def plan_renames_multi(versions: list[tuple[Optional[FileScopes], set[int]]],
                       wordlist: list[str]) -> dict[str, dict[str, str]]:
    """
    versions: successive states of one file [(FileScopes, changed line numbers in that state)].
    Returns qualname -> {old: new} for functions touched by the diff in ANY state, using one
    mapping for every state so that all projected diff sections stay mutually consistent.
    """
    vs = [(fs, ch) for fs, ch in versions if fs is not None]
    touched = set()
    for fs, changed in vs:
        for q, (node, *_rest) in fs.funcs.items():
            if any(node.lineno <= ln <= node.end_lineno for ln in changed):
                touched.add(q)
    reserved = set(BUILTIN_NAMES) | set(keyword.kwlist)
    for fs, _ in vs:
        reserved |= file_identifiers(fs.src)

    plan: dict[str, dict[str, str]] = {}
    for q in sorted(touched):
        fv = [fs.funcs[q] for fs, _ in reversed(vs) if q in fs.funcs]   # latest state first
        cand = set()
        for _, _, elig, _ in fv:
            cand |= elig
        # a name must be eligible in every state where it is present at all
        cand = {n for n in cand if all(n in elig or n not in present for _, _, elig, present in fv)}
        if not cand:
            continue
        order = []
        for node0 in [f[0] for f in fv]:
            for n in sorted((n for n in ast.walk(node0) if isinstance(n, ast.Name)),
                            key=lambda n: (n.lineno, n.col_offset)):
                if n.id in cand and n.id not in order:
                    order.append(n.id)
        mapping, k = {}, 0
        for old in order:
            while True:
                new = f"{wordlist[k % len(wordlist)]}_{k // len(wordlist) + 1}"
                k += 1
                if new not in reserved:
                    break
            mapping[old] = new
        plan[q] = mapping
    return plan


def plan_renames(base: Optional[FileScopes], post: Optional[FileScopes],
                 base_changed: set[int], post_changed: set[int],
                 wordlist: list[str]) -> dict[str, dict[str, str]]:
    return plan_renames_multi([(base, base_changed), (post, post_changed)], wordlist)


def apply_plan(fs: FileScopes, plan: dict[str, dict[str, str]]) -> tuple[str, int]:
    """Rename Name nodes in each planned function's own scope. Line count is preserved."""
    edits: dict[int, list[tuple[int, int, str]]] = {}
    n_sites = 0
    for q, mapping in plan.items():
        if q not in fs.funcs:
            continue
        node = fs.funcs[q][0]
        for n in _own_nodes(node):
            if isinstance(n, ast.Name) and n.id in mapping:
                edits.setdefault(n.lineno, []).append((n.col_offset, n.end_col_offset, mapping[n.id]))
                n_sites += 1
    lines = split_lines(fs.src)
    for ln, items in edits.items():
        b = lines[ln - 1].encode("utf-8")
        for s, e, new in sorted(items, reverse=True):
            b = b[:s] + new.encode("utf-8") + b[e:]
        lines[ln - 1] = b.decode("utf-8")
    return "".join(lines), n_sites


# ----------------------------------------------------------------------------- strict V2

_COMPS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
_FIELD_REASON = {"attr": "attribute renamed", "arg": "keyword/parameter renamed",
                 "value": "constant changed", "name": "def/class/import/except name changed",
                 "asname": "import changed", "module": "import changed", "rest": "pattern name changed"}


def strict_equiv(a_src: str, b_src: str) -> tuple[bool, str]:
    """
    Strict V2: b must equal a except for alpha-renaming of eligible function-local names,
    applied to EVERY occurrence in that function's own scope, consistently and injectively.
    Every non-Name field (attribute names, keyword names, constants/strings, def/class names,
    parameters, imports, except-as names) must be identical. Names at module level, in class
    bodies, lambdas or comprehension bodies must be unchanged.
    """
    try:
        A, B = ast.parse(a_src), ast.parse(b_src)
        compile(b_src, "<t1p>", "exec")
    except SyntaxError as e:
        return False, f"SyntaxError: {e.msg}"
    fa = FileScopes(a_src)
    A = fa.tree                                   # same node objects as the eligibility index
    elig_by_node = {id(v[0]): v[2] for v in fa.funcs.values()}
    a_ids = file_identifiers(a_src)
    maps: dict[int, dict[str, str]] = {}

    def name_pair(x, y, fn):
        if fn is None:
            return None if x.id == y.id else f"rename outside a function scope: {x.id}"
        m = maps.setdefault(id(fn), {})
        if m.setdefault(x.id, y.id) != y.id:
            return f"inconsistent rename of {x.id}"
        if x.id != y.id:
            if x.id not in elig_by_node.get(id(fn), set()):
                return f"non-local/ineligible name renamed: {x.id}"
            if y.id in a_ids:
                return f"new name collides with existing identifier: {y.id}"
        return None

    def walk(x, y, fn):
        if type(x) is not type(y):
            return f"structure: {type(x).__name__} vs {type(y).__name__}"
        if isinstance(x, ast.Name):
            return name_pair(x, y, fn)
        for field in x._fields:
            vx, vy = getattr(x, field, None), getattr(y, field, None)
            # scope that the children of this field belong to
            if isinstance(x, _FUNC_NODES) and field == "body":
                sub = x
            elif isinstance(x, (ast.Lambda, ast.ClassDef)) and field == "body":
                sub = None
            elif isinstance(x, _COMPS) and field in ("elt", "key", "value"):
                sub = None
            elif isinstance(x, _COMPS) and field == "generators":
                if len(vx) != len(vy):
                    return "structure: comprehension generators"
                for i, (gx, gy) in enumerate(zip(vx, vy)):
                    r = walk(gx.iter, gy.iter, fn if i == 0 else None)
                    if r:
                        return r
                    for f2 in ("target", "ifs"):
                        r = walk_field(getattr(gx, f2), getattr(gy, f2), None)
                        if r:
                            return r
                    if gx.is_async != gy.is_async:
                        return "structure: comprehension async"
                continue
            else:
                sub = fn
            r = walk_field(vx, vy, sub)
            if r:
                return r if not isinstance(r, tuple) else _FIELD_REASON.get(field, f"{field} changed")
        return None

    def walk_field(vx, vy, sub):
        if isinstance(vx, list):
            if not isinstance(vy, list) or len(vx) != len(vy):
                return "structure: list length"
            for ex, ey in zip(vx, vy):
                r = walk_field(ex, ey, sub)
                if r:
                    return r
            return None
        if isinstance(vx, ast.AST):
            return walk(vx, vy, sub)
        return None if vx == vy else ("scalar",)

    r = walk(A, B, None)
    if r:
        return False, r
    for m in maps.values():
        news = [v for k, v in m.items() if k != v]
        if len(news) != len(set(news)) or set(news) & set(m.keys()):
            return False, "non-injective rename"
    # bytecode check: global/attribute names and closure variables must be identical everywhere
    def code_sig(co):
        sig = [(co.co_name, co.co_names, co.co_freevars, co.co_cellvars, len(co.co_varnames))]
        for c in co.co_consts:
            if hasattr(c, "co_code"):
                sig += code_sig(c)
        return sig
    if code_sig(compile(a_src, "<a>", "exec")) != code_sig(compile(b_src, "<b>", "exec")):
        return False, "bytecode signature changed (global/attribute/closure names differ)"
    # independent check on the renamed file: every new name must itself be an eligible local
    fb = FileScopes(b_src)
    q_of = {id(v[0]): q for q, v in fa.funcs.items()}
    for fid, m in maps.items():
        renamed = {v for k, v in m.items() if k != v}
        if not renamed:
            continue
        q = q_of.get(fid)
        if q is None or q not in fb.funcs or not renamed <= fb.funcs[q][2]:
            return False, f"renamed names not clean locals in output: {sorted(renamed)}"
    return True, ""


# ----------------------------------------------------------------------------- convenience

def transform_t1_prime(source: str, wordlist: Optional[list[str]] = None,
                       changed_lines: Optional[set[int]] = None) -> tuple[str, bool, str]:
    """Single-file helper (used by unit tests): rename locals in all (or touched) functions."""
    wl = wordlist or load_wordlist()
    try:
        fs = FileScopes(source)
    except SyntaxError as e:
        return source, False, f"SyntaxError: {e.msg}"
    lines = changed_lines if changed_lines is not None else set(range(1, len(split_lines(source)) + 1))
    plan = plan_renames(None, fs, set(), lines, wl)
    new_src, n = apply_plan(fs, plan)
    if n == 0:
        return source, True, "no-op"
    ok, why = strict_equiv(source, new_src)
    if not ok:
        return source, False, why
    return new_src, True, ""
