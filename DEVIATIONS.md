# DEVIATIONS.md — Protocol Deviations Log

> Any modification to PLAN.md, experimental configurations, prompts, seeds, or sample filters made after preregistration MUST be formally recorded here prior to execution.

## Log of Deviations

### DEV-001: Reasoner Token Prediction Adjustment & Prompt Conciseness Directive
- **Date:** 2026-11-19
- **Scope:** Reasoning models (`gpt-oss:20b`, `nemotron-cascade-2:latest`).
- **Trigger:** Pilot audit revealed that `num_predict: 2048` caused `done_reason == "length"` and empty JSON content because internal `<think>` tokens consumed the generation budget prior to writing output.
- **Allowed Adjustment per PLAN.md Section 11.4:**
  1. Set `num_predict: 4096` for reasoning models (`gpt-oss:20b`, `nemotron-cascade-2:latest`) to accommodate both reasoning tokens and complete output schema.
  2. Added explicit conciseness directive uniformly to the shared system prompt in `config/prompts.yaml` across all three models: *"Keep your reasoning brief (under 150 words) if reasoning, then immediately output the final JSON."*
- **Empirical Verification:** Test on previously failed job `astropy-17800` succeeded with `done_reason == "stop"` and `parse_ok == True`.
- **Pre-Registration Impact:** Pre-registered before freezing `PREREG.md` for full execution.

### DEV-002: Disclosure of Early Pilot Summary & Rule 5 Strict Enforcement
- **Date:** 2026-11-25
- **Scope:** Confirmatory Analysis Protocol (PLAN.md Section 0, Rule 5).
- **Trigger:** During execution monitoring, a response of the AI assistant used by the author in the working conversation cited pilot-level preliminary flip-rate figures ($B = 1.7\%$, $E(T_1) = 21.6\%$) using overly strong phrasing ("mathematical proof").
- **Mitigation & Compliance:**
  1. Pilot data (`pilot_prs.jsonl`, $N=30$) remains strictly disjoint from the full confirmatory dataset (`selected_prs.jsonl`, $N=200$) and is excluded from final inference.
  2. No full-run flip rates or effect sizes have been or will be computed/inspected prior to full completion and passing of the quality gate (`parse_ok >= 0.95`).
  3. All confirmatory claims will be restricted to cluster-level (PR-level, $N=200$) GEE and 10,000-replicate cluster bootstrap CIs with Holm-Bonferroni correction, plus V2 verification, prompt-length covariate control, and directional FP checks.

### DEV-003: `gpt-oss:20b` Truncation Rescue Protocol & `nemotron` Pre-Flight Gate (Pre-Registered Prior to Testing)
- **Date:** 2026-11-25
- **Scope:** Harness integrity (`done_reason == "length"` on `gpt-oss:20b` at $\tau=0.0$) and `nemotron-cascade-2:latest` launch gate.
- **Trigger:** Quality-only gate audit (zero flips inspected) showed `gpt-oss:20b` at $\tau=0.0$ had `parse_ok` between `0.835` and `0.897` (below the `0.95` gate), with `eval_count` truncated at `4096` (whereas PLAN.md Section 8.6 originally specified `8192`). Notably, the DEV-001 conciseness directive did not prevent multi-thousand-token reasoning chains.
- **Pre-Registered Decision Rule (Adopted Prior to Rescue/Equivalence Testing & Without Inspecting Flips):**
  1. **Rescue test:** Re-run the stratified sample of 30 `length`-failed jobs (`data/manifest/gpt_oss_dev003_test_ids.json`, seed=42) at `num_predict: 8192` with identical seeds.
  2. **Equivalence (Determinism) test:** Re-run 50 randomly sampled passing jobs (`done_reason == "stop"`, `parse_ok == True`) at `num_predict: 8192` with identical seeds; outputs must match the original runs (`>= 99%` verdict/content equivalence) to justify merging.
  3. **Prefix continuity test:** In the 30 failed jobs, compare the first 4,096 tokens of the new `thinking_raw` against the truncated original `thinking_raw` to verify continuation of the same generation.
  4. **Post-rerun cell-level quality gate:** Evaluate each `(model, tau, condition)` cell separately (separating `is_positive_control` and `rep > 0` determinism runs from the 200 primary `orig` runs):
     * If `parse_ok >= 0.95` in the cell $\to$ **confirmatory**.
     * If `parse_ok < 0.95` in the cell $\to$ **exploratory only**, accompanied by worst-case bounds (PLAN.md Section 13.8 item 7).
     * If the majority of cells for a `(model, tau)` fail `< 0.95` $\to$ that `(model, tau)` stratum is excluded from confirmatory inference and reported descriptively only.
  5. **Fallback if equivalence fails (`< 99%`):** Do NOT merge incompatible reruns; treat failures as missing with worst-case sensitivity bounds (`failed = flip` vs `failed = no flip`) and complete-case comparison. Any alternative sampling change (e.g., `repeat_penalty` at $\tau=0$) would require a separate pre-registered DEV after consulting the model card and would not be chosen based on flip results.
  6. **Missingness & Subset Separation Commitment (Pre-Registered for Analysis):** Failure/truncation rates themselves will be modeled/reported by `repo`, diff length, and `condition` as part of quality auditing. In all primary analyses, `is_positive_control == True` (50 Change-PRs) and `rep > 0` (100 determinism repeats) will be strictly separated from the 200 primary `orig` baselines.
  7. **Non-Destructive Storage & Merge Rule (PLAN.md Section 0 Rule 1):** Original `runs/` files are NEVER overwritten. All rescue and equivalence tests are written to `runs_rescue/gpt-oss_20b/` with `job_id`, `parent_job_id`, and `num_predict: 8192`. Merge rule: *for `done_reason == "length"` jobs only, the adopted result for analysis is the rescue run if it terminates with `done_reason == "stop"` and `parse_ok == True` (subject to $\ge 99\%$ equivalence on the 50 passing controls).*
  8. **Sampling Regime Note ($\tau=0.0$ vs Modelfile Default):** `gpt-oss:20b` specifies `temperature: 1.0` in its Ollama Modelfile. Greedy decoding ($\tau=0.0$) is therefore an off-recommended stress condition (explaining greedy repetition loops), whereas $\tau=0.7$ is closer to, but not the same as, the publishers' defaults (Modelfile: qwen3-coder temperature 0.7, top_p 0.8, top_k 20, repeat_penalty 1.05; gpt-oss temperature 1.0). The study used top_p 0.95, top_k 40 and repeat_penalty 1.0 for both models, so neither model ran with its recommended full sampling configuration (statement corrected 2026-12-01; the earlier wording that 0.7 is the recommended usage was inaccurate).
  9. **DEV-003 Outcome (2026-11-25):** Rescue & prefix-continuity check was halted after 22 failed $\tau=0.0$ jobs completed in `runs_rescue/gpt-oss_20b/`: prefix continuity failed in **22/22 (0%)** (diverging within the first 5 thinking tokens under identical `seed=101`; interim progress logs had reported 8/8 at 15 min and 10/10 at 25 min before final stop at 22 files). Per Rule 5, rescue reruns are **NOT merged** into `runs/gpt-oss_20b/`. Consequently, `gpt-oss:20b` $\tau=0.7$ cells (`0.967–0.976 >= 0.95`) remain **confirmatory**, while $\tau=0.0$ cells (`< 0.95`) are **exploratory only** with worst-case bounds and missingness auditing.

### DEV-005: `nemotron-cascade-2:latest` Feasibility Gate (Pre-Registered Prior to Diagnostic Timing)
- **Date:** 2026-11-25
- **Scope:** `nemotron-cascade-2:latest` execution feasibility.
- **Trigger:** Measured `107–212 s/call` on 3 pilot jobs (projected ~13 days for 6,500 jobs).
- **Decided before any flip rate was computed:** Yes.
- **Rule:** Diagnose (`/api/ps`, concurrent models / CPU offload). If mean `<= 20 s/call` on 3 calls with the server idle, run the full block; otherwise exclude `nemotron-cascade-2:latest` permanently.
- **If excluded:** Confirmatory analysis proceeds on two models (`qwen3-coder:latest` and `gpt-oss:20b`); Holm-Bonferroni family = `4 transformations x 2 models = 8 tests`. No replacement model will be chosen post-hoc based on results; any third model would require pre-specified criteria (distinct family, size `>= 20B`, latency `<= 20 s/call`, `parse_ok >= 98%` on 100 pilot jobs) and a separate DEV entry.
- **DEV-005 Outcome (2026-11-25):** 3-call diagnostic on idle server (`num_predict=8192`): Call 1 = `65.68s` (404 tok, includes model load), Call 2 = `33.75s` (2783 tok), Call 3 = `12.00s` (972 tok); overall mean = `37.14 s/call` (`> 20.0 s/call`; mean of Calls 2–3 excluding load = `22.88 s/call`, still `> 20.0s`). Note `/api/ps` reported transient `size=0.28GB`, so `gpu_fraction=1.0` is unconfirmed. Per pre-registered rule, `nemotron-cascade-2:latest` is **excluded** for operational feasibility (not quality), and confirmatory Holm family is **8 tests** (`4 x 2`).

### DEV-006: Non-Determinism at $\tau=0.0$ (Gate G2 Failure)
- **Date:** 2026-11-25
- **Scope:** $\tau=0.0$ baseline noise floor $B(\tau=0)$ and paired vs secondary analysis.
- **Trigger:** G2 determinism check on existing $\tau=0.0$ `orig` repeat runs (`p1`, `is_positive_control == False`) showed non-determinism in both models:
  * `qwen3-coder:latest` (50 PRs): identical raw = `0.24` (`12/50`), same `y` = `0.96` (`48/50`).
  * `gpt-oss:20b` (41/50 PRs without truncation): identical raw = `0.024` (`1/41`), same `y` = `0.756` (`31/41`).
- **Rule & Analysis Impact (per PLAN.md Section 10.2 & 13.2 item 3):**
  1. $\tau=0.0$ is NOT deterministic on this server; $B(\tau=0)$ is measured from the 50-PR repeat subset (pairwise average over 3 pairs per PR) rather than assumed zero.
  2. Primary $\tau=0.0$ analysis computes paired $E = X - B$ on the 50-PR subset; secondary $\tau=0.0$ analysis computes $X$ across all 200 PRs minus $B$ from the 50-PR subset (with cluster bootstrap CIs for both).
  3. Primary $\tau=0.7$ analysis is unaffected ($B$ measured from 5 runs across all 200 PRs).

### DEV-007: Primary Confirmatory $\tau$ Specification & PR Inclusion Rule (Pre-Registered Prior to Freeze)
- **Date:** 2026-11-25
- **Scope:** Confirmatory Holm-Bonferroni family (`8 tests`) and PR-level inclusion criteria.
- **Timeline note (added 2026-12-01):** result-file time stamps show that both main batches had already finished when this entry was committed (Qwen3-Coder last run 2026-11-24 08:01 UTC, gpt-oss 2026-11-25 10:24 UTC; entry and manifest freeze committed 2026-11-25 15:20 UTC+2). The designation of $\tau=0.7$ as primary therefore post-dates the runs; the entry's claim that no flip rate had been inspected rests on the author's record only.
- **Pre-Registered Specification:**
  1. **Primary Confirmatory Family (8 tests):** $\tau = 0.7$ across `T1..T4` for both `qwen3-coder:latest` and `gpt-oss:20b` (where $B$ is measured from 5 runs on all 200 PRs and all cells pass `parse_ok >= 0.95`).
  2. **Secondary / Exploratory:** $\tau = 0.0$ (`qwen3-coder:latest` high quality; `gpt-oss:20b` exploratory per `DEV-003`), with $B(\tau=0)$ measured from the 50-PR repeat subset (`DEV-006`).
  3. **PR Inclusion Rule:** A PR enters $E$ for a given `(model, tau, transform)` if it has $\ge 2$ valid `orig` runs and $\ge 1$ valid transform run; excluded PR counts are reported per `(model, transform)`, alongside `complete-case` vs `worst-case` bounds.

### DEV-008: Exclusion of No-Op Variants in `09_analyze.py` (PLAN.md Section 7.1 & 13.1)
- **Date:** 2026-11-26
- **Scope:** Primary & secondary excess-flip analysis (`09_analyze.py`).
- **decided_before_seeing_effect_sizes:** `no` (initial `T2`/`T3` tables were inspected prior to noticing no-op dilution; however, no-op exclusion is pre-specified in PLAN.md Section 7.1 & 13.1, and Gate G3 failed for `T2` [175/200 = 87.5% no-op] and `T3` [102/200 = 51% no-op], with `T4` borderline [80/200 = 40% no-op] and `T1` [62/200 = 31% no-op]).
- **Definition of No-Op:** A `(pr_id, condition)` variant is a no-op if its `prompt_sha256` equals the `prompt_sha256` of `(pr_id, "orig")` for the same `prompt_variant`.
- **Preservation & Reporting Rules:**
  1. Initial unfiltered outputs are preserved untouched in `results/tables/initial_unfiltered/`.
  2. Both estimands will be reported in the manuscript: (a) all 200 PRs (diluted) and (b) applied-only PRs (`T1=138, T2=25, T3=98, T4=120`).
  3. Holm-Bonferroni family remains **8 tests** (`4 transforms x 2 models`); `T2` is retained (reported as low-coverage/inconclusive), and `SESOI` (`+0.05`) and primary $\tau$ (`0.7`) remain unchanged.

### DEV-009: GEE Covariate Standardization & Convergence Fix (`qwen3-coder:latest` `T1`)
- **Date:** 2026-11-26
- **Scope:** H1 GEE (`scripts/10_supplementary_analyses.py`).
- **Trigger:** Initial H1 GEE on `qwen3-coder:latest` `T1` with linear `prompt_eval_count / 1000` hit `IterationLimitWarning` under `Exchangeable` correlation with anomalous `beta_prompt_k = -3.199`.
- **Fix (aligning with PLAN.md Section 13.3):** Replace linear `prompt_k` with standardized `z_log_prompt = zscore(log(prompt_eval_count))`, increase `maxiter=200`, and report both `Exchangeable` and `Independence` working correlations.

### DEV-010: `T1` Transformer Defect (`T1'` Regeneration Required)
- **Date:** 2026-11-26
- **Scope:** `T1` local variable renaming (`src/transforms/t1_rename.py`) and `V2` equivalence audit.
- **Found:** During blinding review of `results/manual_audit_blinded.csv` (later moved to `results/audit_superseded/blinded/`) (53/180 rows contained `var_1`, including attributes, keyword args, string literals, and module-level names).
- **decided_before_seeing_effect_sizes:** `no` (initial `T1` effects were already seen).
- **Action:**
  1. Halt manual audit of `T1` and mark current `T1` results as `preliminary, variants defective`.
  2. Implement `T1'` (scope-aware local-only renaming using `config/transform_wordlist.txt`) + strict `V2` (`ast` + scope verification) + `V4` test check.
  3. Rerun `T1'` jobs only (`1,230` calls per model for `qwen3-coder:latest` and `gpt-oss:20b` after user approval), keeping original `T1` results as flawed/supplementary.
  4. **Pre-Registered Interpretation Rule:**
     * `T1'` is the **primary** reported result for `T1`; original `T1` is retained as flawed/supplementary with defect counts documented.
     * Same pre-registered tests apply (cluster bootstrap on $E$, GEE with `z_log_prompt`, `SESOI = +5pp`, Holm on 8 tests, $\tau = 0.7$ primary, same $B$ from original `orig` runs).
     * If `T1'` 95% CI > `+5pp`: meaningful effect; if `T1'` 95% CI inside `[-5pp, +5pp]`: no meaningful effect (original `T1` effect was from transformer defects); if straddling `+5pp`: inconclusive.
- **Root cause of the original defect (diagnosed 2026-11-26, from code):** `apply_t1_to_diff` picked the first assigned name in `+` lines with a regex and substituted it (word-boundary regex) **only in `+` lines**. It therefore (a) left the same name unrenamed in context/removed lines and hunk headers — in **61/138** changed variants the original name still appears in context or `@@` lines (e.g. `def parse_vowarning(line)` kept, body uses `var_1` → `NameError`); (b) renamed attributes, keyword args, strings, and module-level names that happened to match. A fragment-level `strict_equiv` cannot measure this (110/138 diff fragments do not parse). Note: the `var_1` form itself follows PLAN 7.2 (wordlist word + numeric suffix); the defect was the scope-blind, `+`-only substitution.
- **T1' implementation (2026-11-26):** `src/transforms/t1_prime.py` + `scripts/04b_make_t1_prime.py`.
  * Works on **full files**: base file fetched at `base_commit` from `raw.githubusercontent.com` (cache: `data/src_cache/`), post file obtained by applying the PR hunks (context/removed lines must match exactly). Diffs that list the same file in several sections (per-commit concatenation; 67 PRs) are applied sequentially.
  * One rename mapping per function, shared by every file state, so the projected diff keeps **identical** hunk headers, line counts and `+/-/context` structure; only identifiers differ. Only functions touched by the diff are renamed. All eligible locals in a touched function are renamed (PLAN 7.2 names: wordlist word + numeric suffix, never colliding with any identifier in the file).
  * Eligibility (PLAN 7.2): symtable local+assigned; excludes parameters, global/nonlocal, imported, free/cell, nested def/class names, except-as and match-pattern names, `__` names, builtins, names referenced in nested scopes (lambda, nested def/class, comprehension bodies — checked on the AST because Python 3.12+ inlines comprehensions), names appearing in any string constant of the function (covers `getattr(o,"x")`, `d["x"]`, `f"{x=}"`), and whole functions calling `locals/vars/globals/eval/exec`.
  * Strict V2 (`strict_equiv`) on every file state: full AST comparison where every non-`Name` field must be identical; `Name` changes only for eligible locals, consistent and injective per function; new names must not collide; output-side check that every new name is itself an eligible local; bytecode check that `co_names`, `co_freevars`, `co_cellvars` are identical in every code object. A file failing any check is left unchanged.
  * Unit tests: `tests/test_t1_prime.py` — **22/22 pass** (all edge cases incl. attribute/keyword/string/getattr, def/class/import/module-level, global/nonlocal/param, closure, lambda/comprehension, Python-3.13 inlined comprehension, `locals/eval`, `f"{x=}"`, except-as/dunder, collisions, touched-functions-only, base/post same mapping, execution equivalence, and rejection of every old-T1 defect pattern).
- **G3 gate results (`results/T1p_generation_report.json`):** changed PRs **146/200**, no-op **27.0%** (≤ 40% → pass; old T1 31%). Files: renamed 235, no eligible locals 119, renamed only outside visible lines 20, patch_failed 22, fetch_failed 7, parse_failed 8 (Python 2 syntax), V2-rejected 4 (left unchanged). V2 pass rate among attempted files 98.5%; **100% of shipped variants pass strict V2**. Independent diff-level check on all 146: 0 structure mismatches, 0 non-identifier token changes. 10 changed PRs are partially transformed (another file in the PR failed patch/fetch/parse); 20 no-op PRs include such a file. Overlap with old T1 changed set: 110 PRs.
- **Human review (2026-11-26):** the researcher reviewed all 20 sampled T1' diffs and marked all 20 OK. Server run of `jobs/jobs_t1p.jsonl` authorized.
- **Was pending before any server run:** human review of 20 random T1' diffs (`results/T1p_manual_review_sample.md`, seed 42); then build `T1p` jobs (τ=0.7 ×5 seeds, τ=0, P2 subset) with unchanged seeds/options/prompt digest. `MANIFEST.json` (frozen) is not modified; T1' hashes live in each `meta.json["variants"]["T1p"]`.
- **Run outcome (2026-11-30):** all 2,460 T1' jobs completed (1,230 per model). `scripts/09_analyze.py --t1p` and `scripts/12_paper_analysis.py` reproduce the stored tables bit-for-bit (T1' in the place of T1, Holm family still 8 tests). Applied-only τ=0.7: qwen3-coder E = +7.9 pp [4.2, 12.1] (old T1: +16.9 pp), gpt-oss:20b E = +1.8 pp [-1.3, 5.2] (old T1: +10.7 pp). Under the DEV-010 interpretation rule both are *inconclusive* with respect to SESOI (CI straddles +5 pp), qwen being significantly above 0 (Holm p < 0.001).

### DEV-011: Post-hoc full-file audit of T2/T3/T4 (line-level transformers) and sensitivity analysis
- **Date:** 2026-11-30
- **Scope:** `src/transforms/t2_hints.py`, `t3_comments.py`, `t4_format.py` (applied to added diff lines only, verified at diff-fragment level by `verify.py`), and the interpretation of T2–T4 results.
- **Trigger:** while writing the manuscript, the T1 defect class (scope-blind, added-lines-only regex edits) was recognised in the T2–T4 implementations.
- **decided_before_seeing_effect_sizes:** `no` (all effect sizes were already known).
- **Action:** `scripts/13_audit_t2_t4.py` rebuilds the post-PR files of the original diff and of each variant diff from the cached base files (`data/src_cache/`), and compares full-file ASTs (T2: after removing annotations; class-level annotations flagged). No variant, job, run or frozen file is modified; the primary analysis stays as pre-registered.
- **Result (`results/paper/t2t4_audit.csv`):** T2: 25 applied variants, 20 verified equivalent (15 fully, 5 partially because another file of the PR could not be fetched/parsed), 1 adds a class-level annotation, 4 unverifiable. T3: 98 applied, 83 verified equivalent, **5 not equivalent** (comment-like lines inside docstrings were stripped), 10 unverifiable. T4: 120 applied, 80 verified equivalent, **25 not equivalent** (string-literal content altered, e.g. `'%s:%s'` -> `'%s: %s'`, filter strings, or whitespace inside multi-line strings), 15 unverifiable.
- **Sensitivity (reported in the manuscript, not a replacement of the primary result):** effects re-estimated (a) without the non-equivalent variants and (b) on fully verified variants only. qwen3-coder conclusions unchanged (T3 +8.2 pp [3.2, 13.8] without non-equivalent variants and +7.9 pp [2.6, 14.4] on fully verified variants; T4 +1.5 pp in both). gpt-oss T3/T4 are subset-dependent (T4 +4.9 pp [0.9, 9.3] without non-equivalent variants but +0.9 pp [-2.9, 5.1] on fully verified variants; T3 +3.4 / +4.6 pp [0.2, 9.0]); none was significant after Holm in the primary analysis and they are reported as imprecise.
- **Limitation recorded:** T2–T4 modify added lines only; T1' projects renames onto context/removed lines consistently. This asymmetry is disclosed as a threat to validity.

### DEV-004: `nemotron-cascade-2:latest` 100-Job Pilot Pre-Flight Gate (Pre-Registered Prior to Execution)
- **Date:** 2026-11-25
- **Scope:** `nemotron-cascade-2:latest` full-run authorization.
- **Trigger:** Old pre-`DEV-001` pilot runs ($n=40$) had `parse_ok = 0.625` at `num_predict: 2048`.
- **Pre-Registered Configuration & Gate:**
  * **Settings:** `num_predict: 8192` (matching reasoning-model budget in PLAN.md Section 8.6), `num_ctx: 8192`, `repeat_penalty: 1.0`, shared prompt from `config/prompts.yaml`.
  * **Test Sample:** 100 jobs drawn from `data/manifest/pilot_prs.jsonl` (strictly disjoint from the 200 primary PRs).
  * **Pass Criterion:** `parse_ok >= 0.98` and `done_reason == "length"` rate `<= 0.01` ($\le 1\%$).
  * **Failure Rule:** If the 100-job test fails the gate, apply at most ONE pre-specified parameter/thinking adjustment (documented in `DEVIATIONS.md`), re-run 100 pilot jobs; if it still fails `< 0.98`, **STOP** full `nemotron` execution and exclude `nemotron` rather than wasting compute.

### DEV-012: Post hoc analyses added before submission, and disclosures found during pre-submission review
- **Date:** 2026-12-01
- **decided_before_seeing_effect_sizes:** `no` (all effect sizes were known).
- **Analyses added (`scripts/14_review_analyses.py`, outputs in `results/review/`; the pre-registered primary analysis is unchanged):**
  1. Derivation of E = (p_v - p_o)(1 - 2 p_o) and the attenuation factor mean(1 - 2 p_o); exact within-PR permutation tests of E, the signed shift D and the absolute shift |D| (10,000 permutations, p = (k+1)/(B+1), Holm over 8), BCa intervals; strata by the original verdict with a no-op control; power simulation.
  2. Context budget (max prompt tokens), multi-section diffs, missing replies by condition and as a third outcome, run timeline, aliasing in T1', H1 with an original-prompt covariate, H3 on PR-level E, T1 vs T1' on the common PRs, paired RQ5 contrasts, fault-injection description, P2 flip rate, PR era, test vs source files.
- **Disclosures:**
  * `scripts/08_quick_status.py` (removed from the package; file time stamp 2026-11-22 14:08 UTC+2, during the main batch) prints orig-versus-variant flip rates for Qwen3-Coder. This is incompatible with Rule 5 (no flip rates before the full run finishes) if it was executed before completion. The repository cannot establish whether or when it was executed, and its output was not saved in any file of the package. It has been removed from the replication package.
  * T4 was planned with the Black formatter (PLAN 7.2) and implemented with regular expressions (`src/transforms/t4_format.py`); this was not logged before this entry.
  * The selection script (`scripts/02_select_prs.py`) counts all patch lines, including context, in the 10-400 line criterion, and implements the 8,192-token limit as a 40,000-character limit.
  * The fault injection control (N) applies the first matching mutation of a fixed list, preferring added lines (166 operator or boolean, 15 string or import, 10 integer literal, 7 context-line, 2 none).
  * The registered estimand included no-op PRs; the applied-only estimand (DEV-008) and T1' (DEV-010) are post hoc primary choices.
  * The T1' batch ran after the main batch (Qwen3-Coder 2026-11-26, gpt-oss 2026-11-26 to 2026-11-30); the model was referenced by tag, not digest; the reasoning effort of gpt-oss was not set; retries were not recorded per call; the server hardware was not documented.
- **Not done:** a redesigned content audit (control sample of orig-vs-orig flips, names mapped back, PR weighting, a category for issues already reported on the original, a second coder), file-wide unique and descriptive-synonym renaming variants, rebuilding T2-T4 at file level, a larger model of the same family and a second non-reasoning coder.
- **Addendum (2026-12-01, `scripts/15_review2_analyses.py`):** concentration of the effect per cell (number of PRs with E_p > 0, PRs carrying half of the positive sum); cross-fitted strata (stratum from two original runs, B and X from the other three, averaged over the ten splits) replacing the same-run strata, which are kept as superseded; T1' effect stratified by reuse of neutral names (87 vs 59 PRs); invalid replies by repository and diff length (this fulfils DEV-003 item 6); T2 without PRs created in or before 2015; fault-control rates without context-line faults; the 31 gpt-oss runs that reached the 8,192-token limit (all invalid, `length`). The permutation tests are Monte Carlo (10,000 draws), not exact, and test the sharp null that no PR is affected; they are reported as a complementary test, not as support for H2. The bootstrap p-value is twice the smaller tail fraction (resolution 2/10,000).
- **Status script, wording corrected:** no log or saved output of an execution of `08_quick_status.py` exists in the package or in the available conversation record, but the record is incomplete (earlier sessions are not available), so it cannot be established whether it was run before DEV-007. The manuscript says so.
- **Audit sheet prepared, not coded:** `results/audit_v2/coding_sheet_blinded.csv` (Qwen3-Coder; T1' and T3 0->1 events and an orig-vs-orig control, at most 2 items per PR, names mapped back) with a separate key. Only 69 items could be formed at this cap (33 T1', 24 T3, 12 control) because Qwen3-Coder rarely changes its original verdict; coding by the author and a second coder is still to be done.
- **Portability edits after the freeze (2026-12-01, no behavioural change):** absolute Windows paths in `scripts/01_inspect_dataset.py`, `scripts/02_select_prs.py` and `src/transforms/t1_rename.py` were replaced by paths relative to the repository; the default server address in `src/ollama_client.py` and in two test files is now the environment variable `OLLAMA_URL` (default `http://localhost:11434`). The frozen configuration files, including `config/models.yaml` and `config/config.yaml`, were not changed; see `docs/CONFIG_NOTES.md`.
- **Frozen-manifest check (2026-12-01, `scripts/16_final_audit_A.py`):** 13,492 of the 13,495 hashes in `MANIFEST.json` still match. The three that differ are `DEVIATIONS.md` (this log), `scripts/09_analyze.py` (option `--t1p` added for DEV-010) and `results/quality_gate.csv` (T1' rows added, defective T1 rows renamed). No run file, job file, configuration, prompt or manifest list was changed.


### DEV-013: Same-batch sensitivity re-run of the original and T1' reviews (Qwen3-Coder)
- **Date:** 2026-12-01 (written and committed before the first call of this batch).
- **decided_before_seeing_effect_sizes:** `no` (all effect sizes of the existing runs were known). The new batch's outcome is unknown at the time of writing.
- **Reason:** the T1' runs were issued 2026-11-26, after the main batch of originals (ended 2026-11-24/25), so T1' versus original is confounded with batch (time, server state). The negative control on no-op PRs bounds drift but cannot exclude it.
- **Design:** Qwen3-Coder (`qwen3-coder:latest`), tau = 0.7, prompt P1, seeds 101-105, the 146 PRs where T1' is applied. 5 original runs and 5 T1' runs per PR (1,460 calls) are issued in one batch in random order (shuffle seed 13), `num_ctx` 8,192, same options as the main batch. Script: `scripts/17_dev013_build_and_run.py`; job list `jobs/jobs_dev013.jsonl`; output `runs_dev013/` (the primary `runs/` directory is not touched). Each record stores the Ollama version and the model digest reported by the server at the time of the call.
- **Analysis (fixed now):** the same estimator as the primary analysis (E = X - B, applied PRs, cluster bootstrap over PRs, 10,000 resamples, 95% interval; no Holm correction because this is a single sensitivity contrast), computed with the new originals only (B from the new originals, X from new originals against new T1' runs), and in addition with the new originals against the old T1' runs and the old originals against the new T1' runs.
- **Reporting rule:** the result is reported next to the primary result as a sensitivity analysis, whatever the outcome. Table 9 (primary) is not changed. gpt-oss is not re-run.
- **Not done:** a third model; the fault control at tau = 0.7 with location detection.

- **Addendum (2026-12-01, `scripts/18_t1p_positive_pr_sheet.py`, `scripts/20_code_issue_reports.py`):** the 112-issue sheet for the 22 Qwen3-Coder PRs with E_p > 0 under T1' and the 69-item sheet of DEV-012 were coded with an AI assistant under the author's direction and reviewed by the author (single coder, no second coder), judging each distinct issue against the original diff with the source hidden; five labels (true in diff, true but non-blocking, speculative risk, misread, context limited); outputs in `results/audit_t1p_positive/` and `results/audit_v2/`; reported descriptively in Appendix E.
- **DEV-013 outcome (2026-12-01, `scripts/21_dev013_analysis.py`, `results/dev013/`):** 1,460 calls completed (1 invalid reply); every call recorded Ollama 0.40.4 and model digest 06c1097e…. New originals + new T1': E = +7.5 pp [3.7, 11.8] (16 PRs positive, 126 zero, 4 negative); new originals vs old T1': +8.1 [4.4, 12.3]; old originals vs new T1': +8.1 [4.1, 12.4]; primary (old/old; point estimate reproduced, Table 9 interval [4.2, 12.1]): +7.9. Reported in Appendix E; Table 9 unchanged.

### DEV-014: Exploratory majority-vote and repository-cluster checks (post hoc)
- **Date:** 2026-12-01.
- **decided_before_seeing_effect_sizes:** `no` (all effect sizes were known).
- **What:** `scripts/22_majority_and_repo.py`, output `results/review/majority_vote_and_repo_bootstrap.json`. (1) Majority vote over five runs for Qwen3-Coder T1', using the two independent sets of original runs (main batch and DEV-013 batch) for the majority-level noise floor. (2) Cluster bootstrap over repositories for the Qwen3-Coder T1' and T3 estimates.
- **Status:** exploratory, reported in Appendix E only; the primary analysis is unchanged. A GLMM as primary analysis was considered and not adopted, for the same reason (it would be a further post hoc primary choice).
- **Wording before submission:** 'registered' replaced by 'protocol'/'planned' where it described the self-timestamped protocol; abstract and conclusion state that Qwen3-Coder separates clean from fault-injected diffs poorly (17.0% vs 33.5% blocking at tau = 0).
