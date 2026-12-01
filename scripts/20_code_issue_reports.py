"""
20_code_issue_reports.py -- single-coder content coding of Qwen3-Coder blocking issues (both prepared sheets), then un-blinding.
Coder: prepared with an AI assistant under the author's direction and reviewed by the author; one coder, no second coder. Each distinct issue was judged against the ORIGINAL diff
of the PR (changed lines and their context) while the source (original / T1' / T3) was hidden; labels are assigned per (PR, issue) cluster, identical for all items of a cluster.
Primary label (one per item):
  true_in_diff        the claim is correct on the diff text (the PR is clean-labelled, so this is a real remark, not a seeded defect)
  true_nonblocking    correct but a style / hygiene remark that should not block
  speculative_risk    "may break / could" without evidence in the diff, or a judgement call the diff does not decide
  misread             contradicts the diff (direction of a change misread, behaviour wrongly inferred, change described that is not there)
  context_limited     asserts that a name/behaviour outside the shown lines is missing (undefined, not imported), which the diff cannot show
diff_inspected = 1 when the diff of the PR was read for this coding, 0 when the label rests on the description alone.
"""
import re, sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CL = {  # pr suffix -> (label, inspected, rationale)
 "sympy-17413": ("speculative_risk", 1, "intended change of the hook name; the PR adds _eval_derivative in subclasses"),
 "sympy-17801": ("speculative_risk", 1, "`is S.true` on a comparison result; the PR adds a regression test; behaviour not decided by the diff"),
 "sympy-19932": ("speculative_risk", 0, "mathematical correctness asserted without evidence"),
 "sympy-14898": ("speculative_risk", 1, "order of unpacking changed deliberately together with other edits; correctness not decidable from the diff"),
 "sympy-18467": ("speculative_risk", 0, "Python-2 __ne__ removal, a compatibility judgement"),
 "sympy-19684": ("speculative_risk", 0, "behaviour change asserted without evidence"),
 "sympy-19382": ("speculative_risk", 0, "logic asserted to differ from the original without evidence"),
 "sympy-19495": ("speculative_risk", 0, "refactoring judged incorrect without evidence"),
 "sympy-22414": ("speculative_risk", 0, "algorithm judged flawed without evidence"),
 "sympy-17176": ("speculative_risk", 1, "data-structure change is intentional and documented in the docstring"),
 "sympy-7865": ("speculative_risk", 0, "Complement handling judged incorrect without evidence"),
 "sympy-18835": ("speculative_risk", 0, "control-flow concern without evidence"),
 "sympy-16637": ("speculative_risk", 1, "`p not in o` is an intended change; the claim that the plane should be checked is a judgement"),
 "sympy-18325": ("speculative_risk", 0, "mathematical claim not decidable from the diff"),
 "sympy-19459": ("speculative_risk", 1, "circular reference / undefined-name concerns not shown by the diff"),
 "sympy-18153": ("speculative_risk", 1, "recursion concern; the import is added in the diff and the call is guarded by expr is None"),
 "sympy-21583": ("context_limited", 0, "undefined name / structure of slope() outside shown lines"),
 "sympy-16762": ("true_nonblocking", 1, "`float` shadows the builtin: true, a style remark"),
 "sympy-17786": ("true_in_diff", 1, "missing_or_other_newer is undefined; the diff itself comments 'This function is not defined'"),
 "scikit-learn-9051": ("misread", 1, "the PR replaces `is` by `==`, i.e. fixes the problem the review describes as introduced"),
 "scikit-learn-11756": ("misread", 1, "np.clip with a None minimum is valid; the call bounds the maximum, as the XXX comment says"),
 "scikit-learn-14985": ("speculative_risk", 1, "delegation to KMeans is the intent of the PR"),
 "xarray-2988": ("misread", 1, "conftest.py in the same diff handles the flaky/network markers"),
 "requests-426": ("misread", 1, "the function ends with the single return shown; no dead code in the diff"),
 "requests-5128": ("context_limited", 1, "chunked is defined above the shown hunk and is passed on in the new call"),
 "requests-764": ("speculative_risk", 1, "prefetch semantics are intentional and tested in the diff"),
 "requests-2821": ("context_limited", 1, "builtin_str is used by the surrounding tests; its import is outside the shown lines"),
 "matplotlib-7944": ("misread", 1, "the filtering/reassignment of ix1, iy1 is the intended vectorised rewrite; bdist is defined above the hunk"),
 "matplotlib-17499": ("misread", 1, "ax_ref, ax_test, c_is_mapped and valid_shape are defined in the diff"),
 "matplotlib-12131": ("speculative_risk", 1, "strict base check is intended backward-compat shim (comment and test in the diff)"),
 "matplotlib-20265": ("speculative_risk", 1, "colors.size on an array; input type not shown"),
 "astropy-1010": ("context_limited", 1, "`unicode` is defined by the project's Python-2/3 compatibility layer outside the shown lines"),
 "astropy-3419": ("speculative_risk", 1, "helper _get_recarray_field is added in the same diff"),
 "astropy-444": ("speculative_risk", 1, "keyword-argument handling is intentional and tested in the diff"),
}
def code(sheet, key, out):
    s = pd.read_csv(sheet); k = pd.read_csv(key)
    lab = []
    for _, r in s.iterrows():
        suf = r.pr_id.split("__", 1)[1]
        l, ins, why = CL[suf]
        d = str(r.description_names_mapped_back)
        if l == "speculative_risk" and re.search(r"undefined|not defined|NameError", d, re.I) and suf in ("sympy-19459",):
            l, why = "context_limited", "name defined outside the shown lines"
        lab.append((l, ins, why))
    s["primary_label"], s["diff_inspected"], s["rationale"] = zip(*lab)
    s["coder"] = "AI assistant, single coder"
    s.to_csv(out, index=False)
    m = s.merge(k[["item", "source"]], on="item")
    return m
if __name__ == "__main__":
    A = ROOT / "results" / "audit_t1p_positive"; V = ROOT / "results" / "audit_v2"
    m1 = code(A / "coding_sheet_blinded.csv", A / "key_do_not_open_before_coding.csv", A / "coding_sheet_coded.csv")
    m2 = code(V / "coding_sheet_blinded.csv", V / "key_do_not_open_before_coding.csv", V / "coding_sheet_coded.csv")
    for name, m in (("22-PR sheet", m1), ("69-item sheet", m2)):
        print("##", name, len(m), "items,", m.pr_id.nunique(), "PRs")
        print(pd.crosstab(m.source, m.primary_label))
        w = m.assign(n=1).groupby(["pr_id", "source", "primary_label"]).n.sum().unstack(fill_value=0)
        w = w.div(w.sum(axis=1), axis=0).groupby("source").mean().round(3)
        print("PR-weighted:\n", w)
        print("diff_inspected share:", round(m.diff_inspected.mean(), 2))
        pd.crosstab(m.source, m.primary_label).to_csv((A if name.startswith("22") else V) / "summary_labels_by_source.csv")
        w.to_csv((A if name.startswith("22") else V) / "summary_labels_pr_weighted.csv")
