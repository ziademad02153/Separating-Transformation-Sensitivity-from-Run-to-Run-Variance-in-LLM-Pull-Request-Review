# Pilot Study Gates Audit Report (Gates G1–G6)

- **Total Records Analyzed:** 560
- **Overall Decision:** **ADJUST / PENDING**

## Gate Scorecard

| Gate | Name | Threshold | Status |
|---|---|---|---|
| **G1** | Harness Integrity | parse_ok >= 98%, stop >= 99% | **FAIL** |
| **G2** | Determinism @ tau=0 | match >= 99% across runs | **FAIL** |
| **G3** | Variant Quality | V1/V2 AST pass >= 90% | **PASS** |
| **G4** | Model Baseline | FP(orig) in [5%, 70%] | **PASS** |
| **G5** | Control Sensitivity | N defect detection >= 60% | **PASS** |
| **G6** | Throughput & Feasibility | Operational check | **PASS** |

## Detailed Model Metrics

### Model: `gpt-oss:20b`
- **Parse OK Rate:** 70.0%
- **Stop Reason Rate:** 70.0%
- **Baseline False Positive Rate FP(orig):** 20.0%
- **Negative Control N Detection Rate:** 62.5%
- **Positive Control Detection Rate:** 0.0%
- **Median Latency:** 25.7s
- **Throughput:** 73.3 tokens/sec
- **Projected Full Run (6,500 calls):** 46.4 hours

### Model: `nemotron-cascade-2:latest`
- **Parse OK Rate:** 62.5%
- **Stop Reason Rate:** 62.5%
- **Baseline False Positive Rate FP(orig):** 0.0%
- **Negative Control N Detection Rate:** 37.5%
- **Positive Control Detection Rate:** 0.0%
- **Median Latency:** 23.27s
- **Throughput:** 88.7 tokens/sec
- **Projected Full Run (6,500 calls):** 42.0 hours

### Model: `qwen3-coder:latest`
- **Parse OK Rate:** 98.5%
- **Stop Reason Rate:** 98.5%
- **Determinism Rate (tau=0):** 98.3%
- **Baseline False Positive Rate FP(orig):** 35.0%
- **Negative Control N Detection Rate:** 48.3%
- **Positive Control Detection Rate:** 0.0%
- **Median Latency:** 1.78s
- **Throughput:** 102.4 tokens/sec
- **Projected Full Run (6,500 calls):** 3.2 hours

