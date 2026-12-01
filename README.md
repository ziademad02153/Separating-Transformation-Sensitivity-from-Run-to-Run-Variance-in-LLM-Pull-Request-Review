# Separating Transformation Sensitivity from Run-to-Run Variance in LLM Pull-Request Review

Replication package for the manuscript *Is It the Edit or Is It Noise? Separating Transformation Sensitivity from
Run-to-Run Variance in LLM Pull-Request Review* (`paper/main.pdf`, source in `paper/`).

Two open-weight reviewers (Qwen3-Coder 30B, gpt-oss 20B, served with Ollama 0.40.4) reviewed 200 clean Python pull requests from
SWR-Bench in original form and under four semantics-preserving transformations, five seeded runs per cell at temperature 0.7.
The estimand is the excess flip E = X - B (transformation flip minus the reviewer's own run-to-run flip).

Archived version: [doi:10.5281/zenodo.24724416](https://doi.org/10.5281/zenodo.24724416)

## Contents
| Path | What |
|---|---|
| `PREREG.md`, `DEVIATIONS.md`, `PLAN.md` | Frozen protocol, all deviations (DEV-001..014), full plan |
| `config/` | Models, prompts (P1, P2), seeds, thresholds, T1' word list |
| `src/transforms/` | Transformations T0, T1 (defective, kept for comparison), T1' (scope-aware, strict verifier), T2-T4, N |
| `scripts/` | Pipeline: `04`-`04b` variants, `06` jobs, `07` runner, `09` analysis, `12` paper tables/figures, `13` T2-T4 audit, `14`-`15` post hoc analyses (DEV-012), `16` final audits, `17`+`21` same-batch re-run and its analysis (DEV-013), `18`+`20` content coding of issue reports, `22` majority vote and repository-cluster bootstrap; `results/audit_v2/` holds a content-audit sheet that is coded with an AI assistant under the author's direction and reviewed by the author (single coder, descriptive; DEV-012 addendum) |
| `tests/` | Unit tests (`python tests/test_t1_prime.py`: 22 tests) |
| `jobs/` | Job lists (`jobs_full.jsonl`, `jobs_t1p.jsonl`, `jobs_dev013.jsonl`) |
| `runs/*.zip` | Raw per-call results (reply, parsed verdict, options, token counts), one zip per model; `runs/gpt-oss_20b_rescue_dev003.zip` = DEV-003 rescue run (not merged); `runs/qwen3-coder_dev013.zip` = same-batch re-run (DEV-013) |
| `results/`, `results/paper/` | Aggregated tables (CSV) behind every number in the paper |
| `paper/` | LaTeX source, generated table fragments, figures, `numbers.tex` (macros), compiled `main.pdf` |
| `docs/GIT_HISTORY.txt` | Local git history of the working repository (author-controlled dates; no third-party time stamp) |
| `submission/` | Compiled manuscript, title page and cover letter; the generative-AI tool and model names appear in the submitted manuscript, not in this repository copy |
| `data/manifest/` | `MANIFEST.json` (frozen hashes), PR id lists (`*_ids.jsonl`) |

## Not included
The raw diffs of the upstream repositories (`data/variants/`, source caches) are not redistributed because the upstream
projects have their own licences. `data/manifest/*_ids.jsonl` give instance ids, repositories and base commits; rebuild the
variants from the public SWR-Bench release (https://github.com/ZZR0/SWRench, MIT) with `scripts/02`-`04b`. Variant hashes
are in `data/manifest/MANIFEST.json`.

## Reproducing the numbers
```
unzip runs/qwen3-coder_latest.zip -d runs/ && unzip runs/gpt-oss_20b.zip -d runs/
python scripts/13_audit_t2_t4.py      # needs data/variants and data/src_cache (rebuilt from SWR-Bench)
python scripts/12_paper_analysis.py   # writes results/paper/, paper/tables, paper/figures, paper/numbers.tex
cd paper && pdflatex main && bibtex main && pdflatex main && pdflatex main
```
`12_paper_analysis.py` first reproduces the stored `*_T1p.csv` tables to 1e-9 and stops otherwise.
Python 3.13, see `env/ENVIRONMENT.md` and `env/requirements.lock`.

## Notes
- No licence has been chosen for the code yet; add one before making the repository public.
- Model digests were not stored per call; digests read from the server after the experiments are given in the paper.

## Setup and run order
```
python -m venv .venv && source .venv/bin/activate        # Python 3.13
pip install -r env/requirements.lock
git clone https://github.com/ZZR0/SWRench SWRench         # dataset: SWRench/data/swr_datasets_d5c5.jsonl
export OLLAMA_URL=http://<your-ollama-server>:11434        # only needed to re-run the reviewers
python scripts/02_select_prs.py                            # manifest (already provided in data/manifest)
python scripts/04_make_variants.py --manifest data/manifest/selected_prs.jsonl
python scripts/04b_make_t1_prime.py                        # T1' (needs network for the base files)
python scripts/09_analyze.py --t1p                         # pre-registered analysis with T1'
python scripts/12_paper_analysis.py                        # tables, figures and macros used by the paper
python scripts/13_audit_t2_t4.py                           # full-file audit of T2-T4
python scripts/14_review_analyses.py && python scripts/15_review2_analyses.py   # post hoc analyses (DEV-012)
```
Notes: `docs/CONFIG_NOTES.md` explains the frozen configuration and the `runs/` file counts; `docs/PLAN_CITED_SECTIONS_EN.md` gives an English version of the plan sections cited in the paper;
`PLAN.md` itself is in Arabic. The original `scripts/13`-`15` need `data/variants/` and `data/src_cache/`, which are rebuilt by the scripts above and are not redistributed.

Note: `tests/test_ollama_live.py`, `tests/test_single_model.py` and `tests/test_harness.py` call a running Ollama server with the study models (set `OLLAMA_URL`); all other tests run offline (`tests/test_t1_prime.py`, `tests/test_transforms.py`, `tests/test_analyze.py`).

## Licence
Code (`scripts/`, `src/`, `tests/`): MIT (`LICENSE`). Data, results and documents: CC BY 4.0 (`LICENSE-DATA.md`).
