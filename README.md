<a name="readme-top"></a>

<h1 align="center">CoDraft+</h1>

<p align="center">
  <b>CoDraft+:</b> Adaptive Multi-Model Collaboration for Edge Hardware (&lt;8 GB RAM).<br />
  Shared Canonical Workspace, 4-Tier Resilient JSON Patching, Grounded Evidence Ledger, &amp; Zero Setup Friction.
</p>

<p align="center">
  <a href="https://www.python.org/" target="_blank">
    <img src="https://img.shields.io/badge/python-3.10%2B-blue?style=flat&logo=python&logoColor=white" alt="Python 3.10+">
  </a> |
  <a href="./LICENSE">
    <img src="https://img.shields.io/static/v1?label=license&message=MPL-2.0&color=white" alt="License MPL-2.0">
  </a> |
  <a href="https://orcid.org/0009-0001-6487-5178" target="_blank">
    ORCID (Satyam Saroj)
  </a> |
  <a href="https://orcid.org/0009-0001-2072-4474" target="_blank">
    ORCID (Arpit Patel)
  </a>
</p>

<p align="center">
  ⚡ Runs 100% locally on CPU, CUDA GPU, or Ollama with &lt;8 GB RAM! <a href="#how-to-setup-for-development">Get Started</a>
</p>

Collaborate over one evolving canonical draft. Eliminate multi-agent debate bloat, survive malformed small-model JSON outputs, and execute sequentially under tight edge memory budgets.

```mermaid
flowchart TD
    Q["User Query (q)"] --> QA["QueryAnalyzer: Domain & Complexity C(q)"]
    QA --> FP{"C(q) < threshold ?"}
    FP -- "Yes (Fast Path)" --> Solo["Single-Turn Specialist Draft"]
    Solo --> Store["Shared Canonical Workspace (SQLite WAL + JSONL)"]

    FP -- "No (Iterative Collab)" --> Ctrl["AdaptiveController (Alternates Model A ↔ Model B)"]
    Ctrl --> Pool["Interleaved Edge Model Pool (Alternating Turns, Both SLMs Loaded)"]
    Pool --> Patch["4-Tier ResilientPatcher (JSON → Fenced → Brace/\\n → Heuristic)"]
    Patch --> Store
    Store --> Ledger["EvidenceLedger (Claim Extraction & Pressure V_t)"]
    Ledger --> Stop{"Stop Gate: S_t < 0.20, V_t = 0, Stagnation, or Max Rounds?"}
    Stop -- "Continue (Round t+1)" --> Ctrl
    Stop -- "Converged" --> Out["OrchestrationResult (Final Answer, Claims, Telemetry)"]
```

### Product Overview

CoDraft+ is an adaptive multi-LLM collaboration framework built for resource-constrained consumer laptops and offline edge hardware (<8 GB RAM). Instead of loading massive monolithic models or exchanging verbose, multi-turn conversational transcripts, heterogeneous small language models collaboratively build, patch, and audit **one single evolving canonical draft** inside a versioned, section-addressed workspace.

CoDraft+ interleaves execution across turns, with one small language model generating at a time, to support iterative refinement and claim auditing across complementary checkpoints. Each Hugging Face model stays loaded after its first use, so peak memory covers both models in the pair.

## Cool Features of CoDraft+

- [Shared Canonical Workspace](./codraft/storage.py) — Organizes evolving answers into addressable Markdown sections (`overview`, `methodology`, `limitations`, `conclusion`) with ACID versioning in SQLite `WAL` mode, append-only JSONL history, or ephemeral in-memory storage.
- [Adaptive Collaboration Controller](./codraft/controller.py) — Routes simple queries (`C(q) < complexity_threshold`) through a single-turn fast path and scores multi-turn urgency via $S_t = 0.35\,C(q) + 0.25\,U_t + 0.25\,\Delta_{\text{diff}, t} + 0.15\,V_t$, halting cleanly on stagnation, claim convergence, or max-round budgets.
- [4-Tier Resilient Patcher](./codraft/patcher.py) — Eliminates small-model JSON syntax crashes via a deterministic recovery cascade: (1) direct `json.loads()`, (2) Markdown ```` ```json``` ```` block extraction, (3) outermost `{...}` brace slicing with unescaped newline sanitization, and (4) heuristic prose fallback.
- [Claim-Centric Evidence Ledger](./codraft/evidence.py) — Extracts deduplicated atomic declarative assertions (`Claim` objects), tracks per-model provenance, and computes Laplace-smoothed verification pressure $V_t$. Claims stay `unverified` until something explicitly calls `verify_claim()`; a model's self-reported confidence never verifies them.
- [Query Domain & Complexity Analyzer](./codraft/analyzer.py) — Classifies prompts across `code`, `reasoning`, `factual`, and `general` domains to estimate round budgets and select the optimal initial specialist model.
- [Built-in Local & OpenAI-Compatible Engines](./codraft/engine.py) — Run local models via PyTorch/`Transformers` (with automatic KV caching, CPU thread scaling, and `tokenmonster` support), local `Ollama` daemons with RAM `keep_alive` eviction, or any OpenAI-compatible HTTP endpoint.
- [Live Hardware & Energy Profiler](./codraft/profiler.py) — Captures wall-clock latency, input/output token counts, `psutil` peak resident memory (RSS MB), CPU utilization %, and estimated energy consumption (Joules) per run.
- ⚡ [Interactive Terminal CLI](./codraft/cli.py) — Three subcommands out of the box: `ask` (collaborative workspace drafting), `analyze` (complexity routing inspection), and `run` (standalone model terminal chat).
- 🌐 [FastAPI REST Microservice](./codraft/server.py) — Exposes `/health`, `/analyze`, `/ask`, `/draft/{session_id}`, and `/history/{session_id}` endpoints with full Pydantic schemas and provenance audit trails.
- 🔬 [Multi-Track FP32 Evaluation Suite](./eval/run_full_validation.py) — Standardized E1–E5 benchmark harness evaluating 3 open-weight architectural tracks across intrinsic LM, comprehension, zero-shot reasoning, and collaborative QA tasks.

### Supported Inference Engines, Model Families, Storage Backends, & Evaluation Benchmarks

**Inference Engines:**

- [HuggingFaceEngine](./codraft/engine.py) (default — local PyTorch / Transformers on CPU or CUDA with configurable `fp32` / `fp16` dtype and dynamic context capping)
- [OllamaEngine](./codraft/engine.py) (local quantized edge serving via `http://localhost:11434` with `keep_alive` eviction)
- [OpenAIEngine](./codraft/engine.py) (any OpenAI-compatible `/v1/chat/completions` local or remote server)

**Registered Edge Model Sets (`codraft/model_sets.py`):**

- **Set 1 — Pythia / GPT-NeoX (`pythia`):** [EleutherAI/pythia-14m](https://huggingface.co/EleutherAI/pythia-14m) (14.07M), [EleutherAI/pythia-31m](https://huggingface.co/EleutherAI/pythia-31m) (30.49M), [EleutherAI/pythia-70m](https://huggingface.co/EleutherAI/pythia-70m) (baseline monolith)
- **Set 2 — BabyLM / GPT-BERT (`babylm`):** [babylm-baseline-10m-gpt-bert-causal-focus](https://huggingface.co/BabyLM-community/babylm-baseline-10m-gpt-bert-causal-focus), [babylm-baseline-10m-gpt-bert-mixed](https://huggingface.co/BabyLM-community/babylm-baseline-10m-gpt-bert-mixed), [babylm-baseline-100m-gpt-bert-causal-focus](https://huggingface.co/BabyLM-community/babylm-baseline-100m-gpt-bert-causal-focus)
- **Set 3 — Stentor2 / Llama (`stentor2`):** [StentorLabs/Stentor2-12M](https://huggingface.co/StentorLabs/Stentor2-12M) (12.3M), [StentorLabs/Stentor2-30M](https://huggingface.co/StentorLabs/Stentor2-30M) (30.4M)
- Any local **Ollama** tag (e.g., `qwen2.5:3b`, `gemma3:1b`) or **Hugging Face** causal LM checkpoint

**Workspace Storage Backends (`codraft/storage.py`):**

- `SQLiteStorage` (default — ACID SQLite in `WAL` mode via `codraft_workspace.db` + append-only `draft_history.jsonl`)
- `InMemoryStorage` (lightweight ephemeral store for unit testing and isolated benchmark runs)

**Evaluation Benchmarks & Metrics (`eval/`):**

- **Intrinsic Language Modeling:** Bits-per-byte on three single-paragraph probes (an encyclopedic passage on abelian groups, a short children's story, and the opening of *Nineteen Eighty-Four*). These are illustrative passages, not corpus-level evaluations.
- **Linguistic & Comprehension:** LAMBADA (last-word match), CoLA (Matthews Correlation Coefficient), BoolQ
- **Zero-Shot Reasoning & Science QA:** PIQA, ARC-Challenge, WinoGrande, SciQ, OpenBookQA
- **Collaborative Generation & Systems Profiling:** Token F1, ROUGE-L, BLEU-1, Wald 95% Confidence Intervals, Peak RSS RAM (MB), and Wall-Clock Latency (s)

### Technical Overview

This repository is organized into three core Python components and top-level reproducibility metadata:

- `codraft`: Core orchestration package containing `orchestrator.py`, `analyzer.py`, `controller.py`, `patcher.py`, `evidence.py`, `storage.py`, `engine.py`, `profiler.py`, `model_sets.py`, `config.py`, `types.py`, `cli.py`, and the FastAPI `server.py`.
- `eval`: Empirical benchmarking, checkpoint verification, and subprocess-isolated runners (`benchmark.py`, `benchmark_data.py` with $N=50$ generative queries, `common_suite_data.py` with $N=100$ items per zero-shot task, `benchmark_suite.py`, `metrics.py`, `run_full_validation.py`, `run_worker.py`, and `verify_checkpoints.py`).
- `scripts`: Reproducible SHA-256 pipeline orchestrator (`run_all.py`) and statistical aggregator (`aggregate_verified.py`) outputting verified CSVs, paired Wilcoxon tests, LaTeX tables, and PDF plots.
- `tests`: Automated `pytest` verification suite (`test_codraft.py`) covering 22 core unit and integration tests across all modules.
- Root metadata: `LICENSE` (MPL-2.0) and `requirements.txt`.

## 🚀 Execution & Interfaces

CoDraft+ ships with four zero-boilerplate entrypoints for local inference, REST serving, automated testing, and academic benchmarking.

| Collaborative CLI (`ask`) | Query Router CLI (`analyze`) | Standalone Model CLI (`run`) | FastAPI REST Server |
| :--- | :--- | :--- | :--- |
| `python -m codraft.cli ask "<prompt>"` | `python -m codraft.cli analyze "<prompt>"` | `python -m codraft.cli run pythia-14m` | `uvicorn codraft.server:app --port 8000` |

| E1–E5 Track Benchmark | Full Validation Suite | Offline Checkpoint Audit | Unit Test Suite |
| :--- | :--- | :--- | :--- |
| `python eval/benchmark.py --track pythia` | `python eval/run_full_validation.py` | `python eval/verify_checkpoints.py` | `python -m pytest tests/test_codraft.py -v` |

<details>
<summary><kbd>View FastAPI Endpoints &amp; CLI Flags</kbd></summary>

**FastAPI Endpoints (`codraft/server.py`):**
- `GET /health` — Active engine, storage backend, and configured specialist models
- `POST /analyze?query=...` — Returns domain classification, complexity score $C(q)$, and routing recommendation
- `POST /ask` — Runs async collaborative drafting (`query`, optional `session_id`, `force_rounds`, `enable_evidence`). Returns 409 if `session_id` already has a saved draft
- `GET /draft/{session_id}` — Retrieves current canonical draft state and section map
- `GET /history/{session_id}` — Retrieves full patch lineage and audit trail

**CLI Options (`codraft/cli.py`):**
- `--engine [huggingface|ollama|openai]` — Select inference backend
- `--model-a <name>`, `--model-b <name>` — Choose the two models (required for `ollama` and `openai`)
- `--base-url <url>` — Server address for `ollama` or `openai`. For `openai`, set the key in the `CODRAFT_API_KEY` environment variable
- `--track [pythia|babylm|stentor2]` — Select registered edge model pair
- `--rounds <int>` — Force fixed iteration rounds (e.g., for ablation controls)
- `--storage [sqlite|memory]` — Select SQLite WAL persistence or in-memory execution

</details>

## How to setup for development

- `git clone https://github.com/satyamsrj/codraft-plus.git && cd codraft-plus` — Clone the repository locally.
- `pip install -r requirements.txt` — Install all core runtime and evaluation dependencies (`fastapi`, `uvicorn`, `pydantic`, `httpx`, `psutil`, `pytest`, `tokenmonster`, `transformers`, `scipy`, `matplotlib`, `numpy`). Install CUDA-enabled `torch` separately if targeting GPU acceleration.
- `python -m pytest tests/test_codraft.py -v` — Run all 22 automated unit & integration tests (zero live network or external daemon required).
- `python -m codraft.cli analyze "Compare trade-offs between Kalman filters and particle filters."` — Inspect complexity score $C(q)$, domain detection, and recommended specialist routing.
- `python -m codraft.cli ask "Explain optical flow in autonomous navigation." --track pythia --engine huggingface` — Execute collaborative drafting locally (or, after `ollama pull qwen2.5:3b` and `ollama pull gemma3:1b`, use `--engine ollama --model-a qwen2.5:3b --model-b gemma3:1b`).
- `uvicorn codraft.server:app --host 0.0.0.0 --port 8000` — Boot the FastAPI microservice locally.
- `python -u eval/verify_checkpoints.py` & `python -u scripts/run_all.py --device cuda --dtype fp32 --no-skip` — Download/verify all 8 Hugging Face checkpoints (pass `--offline` once cached) and execute the full SHA-256 verified, subprocess-isolated evaluation matrix.

## Provenance, Privacy & Fail-Closed Guarantees

CoDraft+ operates **100% locally by default** with zero external telemetry collection and enforces strict fail-closed provenance across both runtime inference and academic benchmarking.

<details>
<summary><kbd>More about Empirical Provenance &amp; Fail-Closed Design</kbd></summary>

### Zero Telemetry & Offline-First Execution

- When using `HuggingFaceEngine` (with locally cached checkpoints) or `OllamaEngine` (`http://localhost:11434`), all prompts, canonical drafts (`codraft_workspace.db`), and patch audit logs (`draft_history.jsonl`) remain strictly on your local machine.
- Outbound network connections occur only if you explicitly configure `OpenAIEngine` to call a remote endpoint or allow Hugging Face Hub to download uncached model weights.

### Strict Fail-Closed & Zero-Synthetic-Data Policy

- CoDraft+ never falls back to mock, dummy, or hardcoded synthetic responses.
- If a local Ollama daemon is unreachable, an OpenAI-compatible server fails to connect, or a Hugging Face checkpoint cannot be loaded, `codraft/engine.py` raises an explicit `ConnectionError` prefixed with `SOURCE_UNAVAILABLE`.
- Subprocess-isolated runners (`eval/run_worker.py` and `scripts/run_all.py`) emit SHA-256 checksums for every `.jsonl` log generated locally, while keeping raw run directories excluded from version control via `.gitignore`.

### Evaluation Scope

- Subprocess-isolated E1–E5 generation and ablation suites evaluate $N = 200$ samples per configuration ($50$ queries $\times$ $4$ seeds: `0, 42, 123, 456`) using [`eval/benchmark_data.py`](./eval/benchmark_data.py).
- Deterministic common-suite evaluations in [`eval/common_suite_data.py`](./eval/common_suite_data.py) evaluate $N = 100$ items per task alongside intrinsic Bits-per-Byte (BPB) evaluations and CPU/CUDA systems profiling (`100` measured queries after `5` warm-up queries).

</details>

## 👋 Contributing

Contributions, issue reports, and benchmark extensions are welcome via [GitHub Issues][issues-link] and [Pull Requests][pulls-link].

- Ensure all 22 tests in `tests/test_codraft.py` pass before submitting changes.
- Preserve fail-closed error handling (`SOURCE_UNAVAILABLE` on missing engines/data) with zero synthetic fallbacks.
- Keep runtime artifacts (`*.db`, `*.jsonl`, cache files) ignored via `.gitignore`.

## 📚 Citation

If you use **CoDraft+** or its evaluation suite in your research, please cite the software repository:

```bibtex
@software{saroj2026codraftplus,
  author       = {Saroj, Satyam and Patel, Arpit},
  title        = {{CoDraft+: Adaptive Multi-Model Collaboration through a Shared Canonical Workspace for Resource-Constrained Edge Devices}},
  year         = {2026},
  url          = {https://github.com/satyamsrj/codraft-plus}
}
```

<div align="right">

[![][back-to-top]](#readme-top)

</div>

---

Copyright © 2026 [Satyam Saroj][profile-link]. <br />
This project is [MPL-2.0](./LICENSE) licensed.

<!-- LINK GROUP -->

[back-to-top]: https://img.shields.io/badge/-BACK_TO_TOP-222628?style=flat-square
[profile-link]: https://github.com/satyamsrj
[issues-link]: https://github.com/satyamsrj/codraft-plus/issues
[pulls-link]: https://github.com/satyamsrj/codraft-plus/pulls
