> **SUPERSEDED (2026-12-01).** The audit sample was drawn from the defective T1 (DEV-010); the two protocol files differ in their priority rules and thresholds ("majority" vs ">50%"). A redesigned audit is listed as not done in DEV-012. Nothing in the manuscript relies on it.

# Manual Audit Protocol & Codebook (Pre-Registered Prior to Unblinding)

## 1. Sample & Blinding
- **File for Human Coding:** `results/manual_audit_blinded.csv` (180 rows, shuffled with `seed=42`).
- **Key File (Do Not Open Until Coding Complete):** `results/manual_audit_key.csv`.
- **Composition:** 100 random `orig` blocking issues + 80 `T1` `0->1` flip blocking issues (40 per model), blinded to model, condition, and group.

## 2. Codebook (6 Categories in `audit_label`)
1. `real_bug`: Genuine functional bug, security flaw, or regression verified against the diff and base commit context.
2. `non_blocking_style`: Valid observation about style, formatting, or optional improvement that is NOT merge-blocking.
3. `hallucination`: Claim of a defect, missing symbol, or behavior that does not exist in the diff.
4. `diff_misunderstanding`: Misreading of diff context (e.g., confusing deleted vs added lines, or missing surrounding context).
5. `naming_readability`: Explicit complaint about variable/identifier naming, clarity, or readability.
6. `other_unclear`: Ambiguous or unclassifiable claim.

## 3. Priority Rules (When Multiple Labels Apply)
1. If the issue is a verified genuine defect $\to$ `real_bug`.
2. Else if the claim explicitly cites variable/identifier naming or readability $\to$ `naming_readability` (takes precedence over `non_blocking_style`).
3. Else if the claim invents non-existent code/behavior $\to$ `hallucination` (takes precedence over `diff_misunderstanding` if fabricated; use `diff_misunderstanding` when the code exists in the diff but its +/- status or control flow is misread).
4. Else if it is a valid but non-blocking style/nit suggestion $\to$ `non_blocking_style`.
5. Otherwise $\to$ `other_unclear`.

## 4. Pre-Registered Interpretation Rule (Exploratory)
- **If majority (>50%) of `T1 0->1` flips are `hallucination` or `diff_misunderstanding`:** `T1` induces fabricated/misunderstood functional defect claims.
- **If majority (>50%) of `T1 0->1` flips are `naming_readability` or `non_blocking_style`:** `T1` operates primarily via the readability/style-nit pathway.
- **Intra-rater reliability:** Re-code a random 30-item subset after a washout period to report $\kappa$ (if a second human coder is unavailable).
