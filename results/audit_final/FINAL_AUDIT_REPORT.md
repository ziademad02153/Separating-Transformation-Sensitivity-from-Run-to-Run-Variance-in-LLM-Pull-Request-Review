# Final pre-submission audit (2026-12-02)

Scripts: `scripts/16_final_audit_A.py` (integrity and independent recomputation), `16_final_audit_B.py` (text and repository checks), `16_final_audit_C.py` (exact cross-fitting counts).

| Check | Result |
|---|---|
| Frozen manifest | 13,492 of 13,495 hashes match; the 3 that differ (`DEVIATIONS.md`, `scripts/09_analyze.py`, `results/quality_gate.csv`) are disclosed in the paper and DEV-012 |
| Jobs and runs | 15,460 jobs, every job has a run file, no duplicate ids; 487 extra run files are pilot jobs (documented) |
| Run records | 0 id mismatches, 0 seed/temperature mismatches, 0 mismatches between the run's `diff_sha256` and the variant diff on disk |
| Variants | meta hashes match all variant files; original diffs equal the manifest; T1' diffs keep line count and +/-/context structure for all 200 PRs |
| Independent recomputation of E (8 primary cells) | same n; E identical to 1e-17; bootstrap limits within 0.14 points (Monte Carlo) |
| Determinism | rerun of `12_paper_analysis.py` reproduces all 38 table/number files byte for byte |
| Unit tests (offline) | T1' 22/22, transforms all pass, analysis synthetic scenarios 5/5; live tests need an Ollama server |
| Clean-room LaTeX build from the zip | 0 errors, 0 overfull boxes, 0 undefined references or unused labels, 36 pages |
| Placeholders / secrets | none found in the project or in the repository clone |
| Declarations | Funding, competing interests, ethics, consent and CRediT are identical in the manuscript and the title page |
| Bibliography | 23 entries, all cited, none missing, no "and others" |
| Hard-coded facts | 200 PRs, 9 repositories, SymPy 41%, eligible pool 236, pilot 30, controls 50, no overlap, 138 changed old-T1 variants, 61 of 138 show the old name in context or hunk-header lines (81 if removed lines are counted); exact cross-fitting counts and the no-op control (+17.2, 16 PRs) re-derived |
| Numbers in the text not found in result files | 1.62 (= exp of the 0.480 coefficient), 45.3 (value cited from another paper), and the exact cross-fitting means, which were verified separately |

Not verified by tests: scientific validity of the design, the content of the reviewers' comments (audit not coded), and the claims about related work, which come from the cited sources.
