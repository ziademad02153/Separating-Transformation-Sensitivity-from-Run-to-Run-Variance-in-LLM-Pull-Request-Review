# English summary of the sections of PLAN.md cited in the manuscript

`PLAN.md` (the full plan, written before the experiment) is in Arabic with English technical terms. This file gives an English version of the parts the manuscript cites. The Arabic text remains the authoritative record.

## PLAN 7.1 - General requirements for transformations
- Deterministic: same input and seed give the same output.
- A transformation is applied to the before and after versions of each file with the same rules, then the diff is regenerated, so it remains a real diff and unchanged lines stay identical.
- **No-op rule:** if a transformation changes nothing in a PR, the variant is marked `no_op = True` and is excluded from that transformation's analysis; the counts are recorded.
- No leakage: the prompt never contains the name of the transformation.

## PLAN 7.2 - Transformation list
| ID | Transformation | Rules |
|---|---|---|
| T0 | Identity control | prompt must be byte-identical to the original |
| T1 | Rename local variables | neutral names from a fixed word list with a numeric suffix; exclude parameters, global/nonlocal names, functions that call `locals/vars/globals/eval/exec`, names inside string literals, f-string `{x=}`, dunder names, builtins, keywords and existing names; change only `Name` nodes of local variables, not keyword arguments |
| T2 | Add type hints | only when the type is certain: parameter with a literal default (`int/float/str/bool`); return `-> None` if the function has no `return <expr>` or `yield`; `-> bool` if all returns are `True/False`; never add imports |
| T3 | Remove `#` comments | in affected and context lines, except tool directives (`noqa`, `type:`, `pragma`, `fmt:`, `isort:`); docstrings stay |
| T4 | Reformat | **`black` with default settings (pinned version) on both file versions** (note: implemented with regular expressions instead, see DEV-012) |
| N | Negative control | inject one real fault in one added executable line (comparison flip, removed `not`, constant +-1, swapped arguments), chosen with a seed |

## PLAN 13.1 - Data preparation for the analysis
Merge all runs into one long table (one row per run); drop invalid replies (`parse_ok = False`), no-op conditions (7.1) and warm-up calls; record the number excluded for each reason.

## PLAN 15 - Interpretation matrix
| Scenario | Evidence | Interpretation | Next step |
|---|---|---|---|
| S1: clear effect | lower CI limit of E(c) above +5 pp for one or more transformations, positive dose-response | sensitivity above the noise floor | main empirical result |
| S2: no effect | CI of E(c) inside +-5 pp for all models and transformations | no practically meaningful sensitivity within the design limits | supported negative result |
| S3: noise dominates | B high at tau = 0.7, E indistinguishable from it | single-run review is unreliable | recommend multiple runs; compare B across models |
| S4: model-specific effect | E clearly different between models | sensitivity is a model property | describe only; **no architectural causal claim** |
| S5: effect at tau = 0 only | E > 0 at tau = 0, absent at 0.7 | noise hides the effect in realistic settings | report with a warning against generalising tau = 0 |
| S6: transformation-specific effect | only T1 or T3 | sensitivity to readability or information, not to form | careful interpretation, since T1 and T3 change information (PLAN 7.6) |
