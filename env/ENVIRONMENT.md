# ENVIRONMENT.md — Execution Environment Capture

## 1. Client Environment (Host)
- **OS:** Windows 10/11 x64 (AMD64)
- **Python:** 3.13.3 (tags/v3.13.3:6280bb5, Apr 8 2025, 14:47:33)
- **Git:** git version 2.48.1.windows.1
- **GitPython:** 3.2.1
- **Black:** 26.10.1 (AST-preserving code formatter)
- **LibCST:** 1.9.0 (Concrete Syntax Tree parser & transformer)
- **HTTP Client:** httpx 0.28.1 (async/sync HTTP client)
- **Validation:** jsonschema 4.26.0, pydantic 2.x
- **Stats & Analysis:** scipy 1.18.1, statsmodels 0.15.0, pandas 2.3.2, numpy 2.3.2
- **Requirements Lockfile:** `env/requirements.lock`

## 2. Server Environment (Remote Ollama Host)
- **Endpoint:** `http://10.11.3.181:11434`
- **Ollama Engine Version:** 0.40.4
- **Network Mode:** LAN Private Subnet (No internet exposure, zero external token leak)

### Selected Primary Models (3 Distinct Architectural Families)
1. **Model Tag:** `qwen3-coder:latest`
   - **Family:** `qwen3moe`
   - **Parameter Size:** 30.5B
   - **Quantization:** `Q4_K_M`
   - **Role:** Dedicated Code MoE Specialist

2. **Model Tag:** `gpt-oss:20b`
   - **Family:** `gptoss`
   - **Parameter Size:** 20.9B
   - **Quantization:** `MXFP4`
   - **Role:** Frontier Open-Weights Reasoning Architecture

3. **Model Tag:** `nemotron-cascade-2:latest`
   - **Family:** `nemotron_h_moe`
   - **Parameter Size:** 31.6B
   - **Quantization:** `Q4_K_M`
   - **Role:** Hybrid LatentMoE / High-Throughput Architecture

## 3. Ollama Runtime Configuration
- **Client Inference Mode:** Strictly synchronous, serial HTTP requests (1 in-flight job at a time from this client).
- **Server `OLLAMA_NUM_PARALLEL`:** Not exposed via Ollama HTTP API (`/api/ps` reports `context_length: 8192`, `runner: llamacpp` for `gpt-oss:20b`); remote server host env var requires direct host verification by server admin. Note `/api/ps` showed `qwen3.8:latest` (`size_vram: 0`, unloaded) alongside `gpt-oss:20b`, indicating shared LAN host.
- **Memory Isolation:** Single target model loaded per block (`keep_alive=0` between model transitions).
- **Context Window:** Explicitly parameterized per request (`num_ctx: 8192` in `07_run_jobs.py`).
