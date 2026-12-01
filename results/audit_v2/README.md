# Redesigned content audit (prepared, NOT coded)

Sample: Qwen3-Coder tau=0.7 blocking issues from (a) T1' variant runs and (b) T3 variant runs on PRs whose original runs mostly approve (0->1 events), and (c) a control of original runs on the same kind of PRs (orig-vs-orig 0->1 events); at most 2 items per PR. Names in T1' descriptions are mapped back to the original identifiers (`name_mapping_ambiguous`=1 when a neutral name stood for several originals). The key file reveals the source; open it only after coding.

Codebook labels: real_bug; non_blocking_style; hallucination; diff_misunderstanding; naming_readability; transform_artifact (the comment refers to the renamed/stripped form in a way that is only an artefact of the transformation); pre_existing (the same issue appears in the other original runs of the PR: fill `also_reported_in_other_orig_runs`); other_unclear.
Second coder: 30 items for Cohen's kappa. Analyse with PR weights.
