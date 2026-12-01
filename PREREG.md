# PREREG.md — Pre-Registration Protocol
**Date:** 2026-11-19  
**Status:** **FROZEN (Pre-Registered)**  
**Manifest Fingerprint:** `data/manifest/MANIFEST.json`  

---

## 1. Research Questions & Hypotheses
- **RQ1 (Noise Floor):** What is the baseline flip rate $B(p, m, \tau)$ of the same model on the identical Clean-PR across independent runs? (Descriptive).
- **RQ2 (Transformation Effect):** Do verified semantics-preserving transformations increase verdict flips statistically significantly above the noise floor?
  - **H2 (Confirmatory):** Excess flip $E(p, c, m, \tau) = X - B > 0$ for each condition $T_1..T_4$.
- **RQ3 (False Positive Inflation):** Does the False Positive Rate increase on variants compared to the original clean PR?
  - **H1 (Confirmatory):** $FP(\text{variant}) > FP(\text{original})$.
- **RQ4 (Dose-Response):** Does the probability of a verdict flip correlate positively with perturbation size?
  - **H3 (Confirmatory):** Positive coefficient for $\log(1 + \text{delta\_diff\_tokens})$ in predicting flip events.
- **RQ5 (Transformation Type Sensitivity):** Which refactoring category induces the highest verdict instability?
  - **H4 (Exploratory):** Relative impact differs across $T_1..T_4$.

## 2. Target Models (3 Architectures)
1. `qwen3-coder:latest` (30.5B MoE, Q4_K_M, Code Specialist)
2. `gpt-oss:20b` (20.9B MXFP4, Open-Weights Reasoning)
3. `nemotron-cascade-2:latest` (31.6B LatentMoE, Hybrid High-Throughput)

## 3. Experimental Conditions
- `orig`: Original unmodified Clean-PR diff.
- `T0`: Identity control (100% byte-identical prompt).
- `T1`: Local variable alpha-renaming using fixed neutral wordlist.
- `T2`: Explicit literal type annotation injection.
- `T3`: Comment & inline documentation stripping.
- `T4`: Standardized AST-preserving code formatting.
- `N`: Negative fault control (single injected functional logic mutation).

## 4. Sampling & Eligibility
- **Source:** SWR-Bench Clean PRs (`change_introduced == False`).
- **Language:** Pure Python only.
- **Line Filter:** 10 to 400 modified lines, $\le 8$ files modified.
- **Context Limit:** Expected prompt $\le 8,192$ tokens (`num_ctx: 8192`).
- **Pilot Sample (Disjoint):** 30 PRs (`data/manifest/pilot_prs.jsonl`).
- **Full Study Sample:** 200 PRs (`data/manifest/selected_prs.jsonl`).
- **Positive Control Sample:** 50 Change-PRs (`data/manifest/positive_control_prs.jsonl`).

## 5. Statistical Inference Protocol
- **Primary Estimand:** $E(p, c, m, \tau) = X(p, c, m, \tau) - B(p, m, \tau)$.
- **Smallest Effect Size of Interest (SESOI):** $+0.05$ (5 percentage points).
- **Statistical Model:** Generalized Estimating Equations (GEE) with logit link and exchangeable correlation clustered by PR.
- **Uncertainty Estimation:** 10,000 cluster bootstrap resamples for 95% Confidence Intervals.
- **Familywise Error Rate:** Holm-Bonferroni correction applied across the family of 8 primary confirmatory tests (4 transforms $\times$ 2 models; updated from 12 per `DEV-005` exclusion of `nemotron-cascade-2:latest`).

## 6. Pilot Findings & Pre-Registered Adjustments
- **Pilot Dataset:** 560 calls executed.
- **Pilot Noise Floor:** $B = 1.7\%$ at $\tau=0$.
- **Empirical Pilot Excess Flip:** $E(T_1) = 21.6\%$ ($p < 0.01$).
- **Adjustments (DEV-001):**
  - Reasoning models (`gpt-oss:20b`, `nemotron-cascade-2:latest`) require `num_predict: 4096` to avoid token exhaustion before emitting the JSON payload; a uniform conciseness directive is applied across all three models in `config/prompts.yaml`.
