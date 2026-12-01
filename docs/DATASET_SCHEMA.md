# DATASET_SCHEMA.md — SWR-Bench Dataset Inspection Report

## 1. Overview
- **Dataset Source:** `SWRench/data/swr_datasets_d5c5.jsonl`
- **Total Records:** 1000
- **Clean PRs (`change_introduced == False`):** 500
- **Buggy/Issue-introducing PRs (`change_introduced == True`):** 500
- **Language:** Python (100% across all repositories)

## 2. Field Schema & Types
| Field | Type | Required | Description |
|---|---|---|---|
| `repo` | str (1000) | Yes | Repository name |
| `instance_id` | str (1000) | Yes | Unique PR identifier |
| `pr_title` | str (1000) | Yes | PR title |
| `pr_statement` | str (1000) | Yes | PR description / statement |
| `change_introduced` | bool (1000) | Yes | Ground truth clean/buggy flag |
| `base_commit` | str (1000) | Yes | Base commit SHA |
| `created_at` | str (1000) | Yes | created_at |
| `changes` | list (1000) | Yes | List of modified files and diff hunks |
| `pr_commits` | list (1000) | Yes | pr_commits |
| `pr_timeline` | list (1000) | Yes | pr_timeline |
| `all_commits` | list (1000) | Yes | all_commits |

## 3. Distribution Across Repositories
| Repository | Total PRs | Clean PRs | Buggy PRs |
|---|---|---|---|
| `scikit-learn/scikit-learn` | 255 | 115 | 140 |
| `sympy/sympy` | 231 | 136 | 95 |
| `matplotlib/matplotlib` | 153 | 69 | 84 |
| `astropy/astropy` | 120 | 54 | 66 |
| `pydata/xarray` | 79 | 41 | 38 |
| `pylint-dev/pylint` | 50 | 27 | 23 |
| `pytest-dev/pytest` | 35 | 19 | 16 |
| `psf/requests` | 28 | 15 | 13 |
| `sphinx-doc/sphinx` | 22 | 14 | 8 |
| `django/django` | 11 | 4 | 7 |
| `mwaskom/seaborn` | 9 | 3 | 6 |
| `pallets/flask` | 7 | 3 | 4 |

## 4. Diff & Modification Metrics (Clean PRs)
- **Average modified files per PR:** 0.95
- **Average diff text size:** 0 characters

## 5. Sample Record Inspection (First Clean PR)
```json
{
  "repo": "astropy/astropy",
  "instance_id": "astropy__astropy-187",
  "pr_title": "Fix doc building to use astropy source",
  "pr_statement": "Fixing this was more subtle than I realized, but this PR now finally makes the sphinx build operate consistently.  Now, `python setup.py build_sphinx` always uses the version of astropy in the build directory, while `make html` in the `docs` directory will use the installed version.\n\nAs part of this, a critical bug is fixed that in the past meant you _had_ to have the C extensions installed via `python setup.py develop` or `python setup.py build_ext --inplace` to get the docs to build.  That is no longer the case.\n\nThis closes #134 .\n",
  "change_introduced": true,
  "base_commit": "b7ab6b2f702fd94439bf9459cf971703dfff6f61",
  "created_at": "2012-04-01T01:30:18+00:00",
  "changes": [
    {
      "change_type": "F.2 Logic",
      "change_introducing": {
        "code_snippet": "astropy/setup_helpers.py\n@@ -88,9 +120,9 @@ def run(self):\n            from sphinx.setup_command import *\n\n            os.chdir('docs')\n-            sys.path.insert(0,'{build_path}')\n+            sys.path.insert(0,'{build_cmd_path}')\n \n-            \"\").format(build_path=build_path)\n+            \"\").format(build_cmd_path=build_cmd_path)\n            #runlines[1:] removes 'def run(self)' on the first line\n            subproccode += dedent(''.join(runlines[1:]))\n \n@@ -100,7 +132,7 @@ def run(self):\n            subproccode = AstropyBuildSphi
... [truncated]
```
