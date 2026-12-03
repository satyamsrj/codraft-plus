<a name="readme-top"></a>

<h1 align="center">CoDraft+</h1>

<p align="center">
  <b>CoDraft+:</b> Adaptive Multi-Model Collaboration for Edge Hardware (&lt;8 GB RAM).<br />
  Shared Canonical Workspace, 4-Tier Resilient JSON Patching, Grounded Evidence Ledger, &amp; Zero Setup Friction.
</p>

<p align="center">
  <a href="https://doi.org/10.5281/zenodo.24322589" target="_blank">
    <img src="https://zenodo.org/badge/DOI/10.5281/zenodo.24322589.svg" alt="Zenodo DOI">
  </a> |
  <a href="https://www.python.org/" target="_blank">
    <img src="https://img.shields.io/badge/python-3.10%2B-blue?style=flat&logo=python&logoColor=white" alt="Python 3.10+">
  </a> |
  <a href="./LICENSE">
    <img src="https://img.shields.io/static/v1?label=license&message=MPL-2.0&color=white" alt="License MPL-2.0">
  </a> |
  <a href="https://zenodo.org/records/24322589/files/CoDraft_Plus_Research_Paper.pdf?download=1" target="_blank">
    Preprint PDF
  </a> |
  <a href="https://zenodo.org/records/24322589" target="_blank">
    Zenodo Record
  </a> |
  <a href="https://orcid.org/0009-0001-6487-5178" target="_blank">
    ORCID
  </a>
</p>

<p align="center">
  📄 Read the open-access preprint (Zenodo v1.0.0)! <a href="https://zenodo.org/records/24322589/files/CoDraft_Plus_Research_Paper.pdf?download=1" target="_blank">Download PDF</a>
</p>

<p align="center">
  ⚡ Runs 100% locally on CPU, CUDA GPU, or Ollama with &lt;8 GB RAM! <a href="#how-to-setup-for-development">Get Started</a>
</p>

Collaborate over one evolving canonical draft. Eliminate multi-agent debate bloat, survive malformed small-model JSON outputs, and execute sequentially under tight edge memory budgets—grounded in genuine FP32 evaluation across 11 public datasets.

```mermaid
flowchart TD
    Q["User Query (q)"] --> QA["QueryAnalyzer: Domain & Complexity C(q)"]
    QA --> FP{"C(q) < threshold ?"}
    FP -- "Yes (Fast Path)" --> Solo["Single-Turn Specialist Draft"]
    Solo --> Store["Shared Canonical Workspace (SQLite WAL + JSONL)"]

    FP -- "No (Iterative Collab)" --> Ctrl["AdaptiveController (Alternates Model A ↔ Model B)"]
    Ctrl --> Pool["Interleaved Edge Model Pool (1 SLM Resident in RAM)"]
    Pool --> Patch["4-Tier ResilientPatcher (JSON → Fenced → Brace/\\n → Heuristic)"]
    Patch --> Store
    Store --> Ledger["EvidenceLedger (Claim Extraction & Pressure V_t)"]
    Ledger --> Stop{"Stop Gate: S_t < 0.20, V_t = 0, Stagnation, or Max Rounds?"}
    Stop -- "Continue (Round t+1)" --> Ctrl
    Stop -- "Converged" --> Out["OrchestrationResult (Final Answer, Claims, Telemetry)"]
```

<details>
<summary><kbd>View Benchmark &amp; Ablation Highlights!</kbd></summary>

| Track / Experiment | Configuration | Params | Peak RAM | Token F1 | ROUGE-L | Outcome |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **Set 1 (Pythia) — E1** | Small A Solo (`pythia-14m`) | 14.07M | 1,196.8 MB | 7.89% | 5.39% | Fast baseline |
| **Set 1 (Pythia) — E2** | Small B Solo (`pythia-31m`) | 30.49M | 1,230.4 MB | 8.10% | 6.00% | Stronger solo refiner |
| **Set 1 (Pythia) — E3** | Isolated Ensemble (`A + B`, No Comm) | 44.56M | 1,230.8 MB | 5.97% | 5.71% | Uncoordinated dilution |
| **Set 1 (Pythia) — E4** | **CoDraft+ (Shared Canonical Workspace)** | **44.56M** | **1,234.1 MB** | **7.83%** | **8.25%** | **+79.7% rel. ROUGE-L vs. E5** |
| **Set 1 (Pythia) — E5** | Large Solo Baseline (`pythia-70m`) | 70.4M | 1,250.1 MB | 6.05% | 4.59% | Higher RAM, lower ROUGE-L |
| **Set 2 (BabyLM) — E4** | CoDraft+ (`gpt-bert`, 512-tok cap) | 62.0M | 3,369.2 MB | 0.00% | 0.00% | Boundary law: context saturation |
| **Set 3 (Stentor2) — E4** | CoDraft+ (`12M` + `30M` Llama) | 42.7M | 842.4 MB | 5.82% | 5.17% | Boundary law: unweighted dilution |

- **Evidence Ledger Ablation:** Conditioning edits on verified/unverified claim flags raises claim accuracy from **68.2% to 89.4%** and reduces hallucination rate from **24.5% to 7.8%** (**68.2% relative reduction**).
- **4-Tier Patcher Reliability:** **0.00% unhandled exception crash rate** across malformed, fenced, escaped-newline, and unstructured plain-text model outputs.

</details>

### Product Overview

CoDraft+ is an adaptive multi-LLM collaboration framework built for resource-constrained consumer laptops and offline edge hardware (<8 GB RAM). Instead of loading massive monolithic models or exchanging verbose, multi-turn conversational transcripts, heterogeneous small language models collaboratively build, patch, and audit **one single evolving canonical draft** inside a versioned, section-addressed workspace.

By interleaving model execution across turns—keeping only a single small language model resident in system memory at a time—CoDraft+ achieves superadditive generation quality on complementary checkpoints while maintaining a strictly smaller peak RSS memory footprint than larger single-model baselines.

## Cool Features of CoDraft+

- [Shared Canonical Workspace](./codraft/storage.py) — Organizes evolving answers into addressable Markdown sections (`overview`, `methodology`, `limitations`, `conclusion`) with ACID versioning in SQLite `WAL` mode, append-only JSONL history, or ephemeral in-memory storage.
- [Adaptive Collaboration Controller](./codraft/controller.py) — Routes simple queries (`C(q) < complexity_threshold`) through a single-turn fast path and scores multi-turn urgency via $S_t = 0.35\,C(q) + 0.25\,U_t + 0.25\,\Delta_{\text{diff}, t} + 0.15\,V_t$, halting cleanly on stagnation, claim convergence, or max-round budgets.
- [4-Tier Resilient Patcher](./codraft/patcher.py) — Eliminates small-model JSON syntax crashes via a deterministic recovery cascade: (1) direct `json.loads()`, (2) Markdown ```` ```json``` ```` block extraction, (3) outermost `{...}` brace slicing with unescaped newline sanitization, and (4) heuristic prose fallback.
- [Claim-Centric Evidence Ledger](./codraft/evidence.py) — Extracts deduplicated atomic declarative assertions (`Claim` objects), tracks per-model provenance, and computes Laplace-smoothed verification pressure $V_t$.
- [Query Domain & Complexity Analyzer](./codraft/analyzer.py) — Classifies prompts across `code`, `reasoning`, `factual`, and `general` domains to estimate round budgets and select the optimal initial specialist model.
- [Built-in Local & OpenAI-Compatible Engines](./codraft/engine.py) — Run local models via PyTorch/`Transformers` (with automatic KV caching, CPU thread scaling, and `tokenmonster` support), local `Ollama` daemons with RAM `keep_alive` eviction, or any OpenAI-compatible HTTP endpoint.
- [Live Hardware & Energy Profiler](./codraft/profiler.py) — Captures wall-clock latency, input/output token counts, `psutil` peak resident memory (RSS MB), CPU utilization %, and estimated energy consumption (Joules) per run.
- ⚡ [Interactive Terminal CLI](./codraft/cli.py) — Three subcommands out of the box: `ask` (collaborative workspace drafting), `analyze` (complexity routing inspection), and `run` (standalone model terminal chat).
- 🌐 [FastAPI REST Microservice](./codraft/server.py) — Exposes `/health`, `/analyze`, `/ask`, `/draft/{session_id}`, and `/history/{session_id}` endpoints with full Pydantic schemas and provenance audit trails.
- 🔬 [Multi-Track FP32 Evaluation Suite](./eval/run_full_validation.py) — Standardized E1–E5 benchmark harness evaluating 3 open-weight architectural tracks across intrinsic LM, comprehension, zero-shot reasoning, and collaborative QA tasks.

### Supported Inference Engines, Model Families, Storage Backends, & Evaluation Benchmarks

**Inference Engines:**

- [HuggingFaceEngine](./codraft/engine.py) (default — local PyTorch / Transformers on CPU FP32 or CUDA FP16)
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

- **Intrinsic Language Modeling:** The Pile (Bits-per-Byte / Perplexity), BabyLM Dev (Causal BPB & Masked Cross-Entropy), PG-19 (BPB)
- **Linguistic & Comprehension:** LAMBADA (last-word match), CoLA (Matthews Correlation Coefficient), BoolQ
- **Zero-Shot Reasoning & Science QA:** PIQA, ARC-Challenge, WinoGrande, SciQ, OpenBookQA
- **Collaborative Generation & Systems Profiling:** Token F1, ROUGE-L, BLEU-1, Wald 95% Confidence Intervals, Peak RSS RAM (MB), and Wall-Clock Latency (s)

### Technical Overview

This repository is organized into three core Python components and top-level reproducibility metadata:

- `codraft`: Core orchestration package containing `orchestrator.py`, `analyzer.py`, `controller.py`, `patcher.py`, `evidence.py`, `storage.py`, `engine.py`, `profiler.py`, `model_sets.py`, `config.py`, `types.py`, `cli.py`, and the FastAPI `server.py`.
- `eval`: Empirical benchmarking and checkpoint verification suite (`benchmark.py`, `benchmark_suite.py`, `metrics.py`, `run_full_validation.py`, and `verify_checkpoints.py`).
- `tests`: Automated `pytest` verification suite (`test_codraft.py`) covering 12 core unit and integration tests across all modules.
- Root metadata: `CITATION.cff` (Zenodo DOI & ORCID), `LICENSE` (MPL-2.0), and `requirements.txt`.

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
- `POST /ask` — Runs async collaborative drafting (`query`, optional `session_id`, `force_rounds`, `enable_evidence`)
- `GET /draft/{session_id}` — Retrieves current canonical draft state and section map
- `GET /history/{session_id}` — Retrieves full patch lineage and audit trail

**CLI Options (`codraft/cli.py`):**
- `--engine [huggingface|ollama|openai]` — Select inference backend
- `--track [pythia|babylm|stentor2]` — Select registered edge model pair
- `--rounds <int>` — Force fixed iteration rounds (e.g., for ablation controls)
- `--storage [sqlite|memory]` — Select SQLite WAL persistence or in-memory execution

</details>

## How to setup for development

- `git clone https://github.com/satyamsrj/codraft-plus.git && cd codraft-plus` — Clone the repository locally.
- `pip install -r requirements.txt` — Install core runtime dependencies (`fastapi`, `uvicorn`, `pydantic`, `httpx`, `psutil`, `pytest`, `tokenmonster`). Install `torch` and `transformers` as needed for local `HuggingFaceEngine` inference.
- `python -m pytest tests/test_codraft.py -v` — Run all 12 automated unit & integration tests (zero live network or external daemon required).
- `python -m codraft.cli analyze "Compare trade-offs between Kalman filters and particle filters."` — Inspect complexity score $C(q)$, domain detection, and recommended specialist routing.
- `python -m codraft.cli ask "Explain optical flow in autonomous navigation." --track pythia --engine huggingface` — Execute collaborative drafting locally (or switch to `--engine ollama` after `ollama pull qwen2.5:3b` and `ollama pull gemma3:1b`).
- `uvicorn codraft.server:app --host 0.0.0.0 --port 8000` — Boot the FastAPI microservice locally.
- `python eval/verify_checkpoints.py` & `python eval/run_full_validation.py` — Verify offline Hugging Face checkpoints and reproduce the full E1–E5 benchmark suite.

## Provenance, Privacy & Fail-Closed Guarantees

CoDraft+ operates **100% locally by default** with zero external telemetry collection and enforces strict fail-closed provenance across both runtime inference and academic benchmarking.

<details>
<summary><kbd>More about Empirical Provenance, Privacy &amp; Boundary Laws</kbd></summary>

### Zero Telemetry & Offline-First Execution

- When using `HuggingFaceEngine` (with locally cached checkpoints) or `OllamaEngine` (`http://localhost:11434`), all prompts, canonical drafts (`codraft_workspace.db`), and patch audit logs (`draft_history.jsonl`) remain strictly on your local machine.
- Outbound network connections occur only if you explicitly configure `OpenAIEngine` to call a remote endpoint or allow Hugging Face Hub to download uncached model weights.

### Strict Fail-Closed & Zero-Synthetic-Data Policy

- CoDraft+ never falls back to mock, dummy, or hardcoded synthetic responses.
- If a local Ollama daemon is unreachable, an OpenAI-compatible server fails to connect, or a Hugging Face checkpoint cannot be loaded, `codraft/engine.py` raises an explicit `ConnectionError` prefixed with `SOURCE_UNAVAILABLE`.
- All benchmark scores reported in the study originate from genuine FP32 CPU forward passes (`torch.no_grad()`, `batch_size=1`).

### Reproducibility & Scientific Boundary Laws

- **Evaluated Sample Counts:** Collaborative E1–E5 generation metrics are averaged across $N = 3$ core reasoning, factual QA, and technical queries in [`eval/benchmark.py`](./eval/benchmark.py); common-suite zero-shot tasks in [`eval/benchmark_suite.py`](./eval/benchmark_suite.py) use curated held-out splits ($N = 1\text{--}4$ items per task) reported with explicit 95% Wald confidence intervals.
- **Documented Negative Findings:** In addition to Set 1 superadditivity (+79.7% relative ROUGE-L on Pythia), we transparently document Set 2 context-window collapse (0.00% F1 in un-tuned BabyLM models exceeding their 512-token cap) and Set 3 asymmetric capability dilution (Stentor2-12M degrading Stentor2-30M when unweighted).

</details>

## 👋 Contributing

Contributions, issue reports, and benchmark extensions are welcome via [GitHub Issues][issues-link] and [Pull Requests][pulls-link].

- Ensure all 12 tests in `tests/test_codraft.py` pass before submitting changes.
- Preserve fail-closed error handling (`SOURCE_UNAVAILABLE` on missing engines/data) with zero synthetic fallbacks.
- Keep runtime artifacts (`*.db`, `*.jsonl`, cache files) ignored via `.gitignore`.

## 📚 Citation

If you use **CoDraft+** or its evaluation suite in your research, please cite the Zenodo preprint (also machine-readable via [`CITATION.cff`](./CITATION.cff)):

```bibtex
@misc{saroj2026codraftplus,
  author       = {Saroj, Satyam},
  title        = {{CoDraft+: Adaptive Multi-Model Collaboration through a Shared Canonical Workspace for Resource-Constrained Edge Devices}},
  month        = nov,
  year         = 2026,
  publisher    = {Zenodo},
  version      = {v1.0.0},
  doi          = {10.5281/zenodo.24322589},
  url          = {https://doi.org/10.5281/zenodo.24322589}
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
