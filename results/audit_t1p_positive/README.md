# Content coding: PRs with E_p > 0 under T1' (Qwen3-Coder, tau = 0.7)

22 PRs (E_p > 0 of 146 applied PRs; `E_p_all_prs.csv`); 112 items = first blocking issue of each blocking T1' run (79) and each blocking original run (33) of those PRs, shuffled, neutral names mapped back to original identifiers.

- `coding_sheet_blinded.csv`: the sheet as prepared (source hidden). `key_do_not_open_before_coding.csv`: source of each item.
- `coding_sheet_coded.csv`: `primary_label`, `diff_inspected`, `rationale` per item (`scripts/20_code_issue_reports.py`). Labels were assigned per distinct issue against the original diff with the source hidden; single coder (prepared with an AI assistant under the author's direction and reviewed by the author), no second coder.
- `summary_labels_by_source.csv`, `summary_labels_pr_weighted.csv`: counts and PR-weighted shares per source. Reported descriptively in Appendix E of the paper; the labels do not validate the reviewer.
