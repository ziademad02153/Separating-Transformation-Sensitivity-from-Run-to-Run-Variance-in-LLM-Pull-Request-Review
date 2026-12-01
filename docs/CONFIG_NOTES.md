# Configuration notes

The configuration files are frozen (hashes in `data/manifest/MANIFEST.json`) and were not edited after the freeze. Two things differ from what a reader might assume:

1. `config/models.yaml` lists `top_p: 1.0` and `top_k: 1`. These are the **tau = 0 (greedy)** values. `scripts/07_run_jobs.py` overrides them at **tau = 0.7** with `top_p = 0.95` and `top_k = 40`, and always sets `repeat_penalty = 1.0`, `num_ctx = 8192`, and `num_predict` = 2048 (Qwen3-Coder) or 4096 (gpt-oss). The manuscript reports the values actually used.
2. `config/config.yaml` and `env/ENVIRONMENT.md` give `http://localhost:11434` as the server address; the experiments were run against a private LAN Ollama server whose address is not published here. To reproduce, point the scripts at your own server by editing that file or by setting the environment variable `OLLAMA_URL` (default `http://localhost:11434`).

`runs/` contains 15,947 result files: 15,460 are analysed in the paper (13,000 main-condition and control runs, 2,460 runs of the T1' batch) and 487 belong to pilot jobs that are not listed in `jobs/jobs_full.jsonl` and are excluded by all analysis scripts.
