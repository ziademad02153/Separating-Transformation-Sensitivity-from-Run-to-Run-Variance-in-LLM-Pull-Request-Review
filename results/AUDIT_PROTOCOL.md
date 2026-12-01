> **SUPERSEDED (2026-12-01).** The audit sample was drawn from the defective T1 (DEV-010); the two protocol files differ in their priority rules and thresholds ("majority" vs ">50%"). A redesigned audit is listed as not done in DEV-012. Nothing in the manuscript relies on it.

# Manual Audit Protocol & Codebook (Blinded, Human-Coded)

## 1. Blinding & Sample
- **File for coding:** `results/manual_audit_blinded.csv` (180 randomly shuffled items, `seed=42`; `model`, `condition`, `sample_type`, and `job_id` stripped).
- **Key file (kept separate until coding completes):** `results/manual_audit_key.csv` (100 random `orig` blocking issues + 40 `T1` `0->1` flips per model).
- **Reliability:** Re-code a 30-item subset after a cooling-off period for intra-rater $\kappa$ (or second human coder if available).

## 2. Categories (6 Labels)
1. `real_bug`: Genuine defect verified against the diff and base-commit repo context.
2. `non_blocking_style`: Valid or subjective style/refactor/nitpick suggestion that is not merge-blocking.
3. `hallucination`: Claims a bug/behavior/symbol that does not exist in the diff.
4. `diff_misunderstanding`: Misreads valid diff syntax, control flow, or surrounding context.
5. `naming_readability`: Explicitly objects to identifier naming, clarity, or readability.
6. `other_unclear`: Ambiguous or does not fit categories 1–5.

## 3. Priority Rules (Pre-Registered)
- `naming_readability` vs `non_blocking_style`: If the issue explicitly cites variable/identifier naming or readability, code as `naming_readability`; otherwise `non_blocking_style`.
- `hallucination` vs `diff_misunderstanding`: If the claimed symbol/line/behavior is factually absent from the diff, code as `hallucination`; if it refers to real diff lines but misinterprets their logic, code as `diff_misunderstanding`.

## 4. Pre-Registered Interpretation Rule (Exploratory)
- If the majority of `T1 0->1` flips are coded as `hallucination` or `diff_misunderstanding`, `T1` induces spurious functional defect claims.
- If the majority of `T1 0->1` flips are coded as `naming_readability` or `non_blocking_style`, `T1` acts primarily through readability/style sensitivity.
