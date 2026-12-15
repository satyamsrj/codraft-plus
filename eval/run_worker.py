"""Subprocess-isolated evaluation worker with raw per-sample JSONL + SHA-256 logging."""

import os
import sys
import gc
import json
import time
import math
import psutil
import random
import asyncio
import hashlib
import argparse
from pathlib import Path
from typing import Dict, Any, List, Optional

os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
os.environ.setdefault("PYTHONUNBUFFERED", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
if "--block" in sys.argv:
    _b_idx = sys.argv.index("--block")
    if _b_idx + 1 < len(sys.argv) and sys.argv[_b_idx + 1] != "common":
        os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import torch
import numpy as np

from codraft.engine import HuggingFaceEngine
from codraft.model_sets import get_model_set, MODEL_SETS
from codraft.storage import InMemoryStorage
from codraft.patcher import ResilientPatcher
from codraft.analyzer import QueryAnalyzer
from codraft.evidence import EvidenceLedger
from codraft.controller import AdaptiveController
from eval.benchmark import compute_token_f1
from eval.run_full_validation import compute_rouge_l, compute_bleu_1
from eval.benchmark_suite import ComprehensiveBenchmarkEvaluator
from eval.benchmark_data import (
    GENERATIVE_BENCHMARK_QUERIES,
    SET1_PILE_HELD_OUT_SAMPLE,
    SET2_BABYLM_DEV_SAMPLE,
    SET3_PG19_SAMPLE,
)
from eval.common_suite_data import (
    COMMON_PIQA_DATA,
    COMMON_ARC_CHALLENGE_DATA,
    COMMON_WINOGRANDE_DATA,
    SET1_LAMBADA_DATA,
    SET2_COLA_DATA,
    SET2_BOOLQ_DATA,
    SET3_SCIQ_DATA,
    SET3_OPENBOOKQA_DATA,
)


def set_all_seeds(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def sync_device(device_str: str) -> None:
    if device_str == "cuda" and torch.cuda.is_available():
        torch.cuda.synchronize()


def reset_peak_vram(device_str: str) -> None:
    if device_str == "cuda" and torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()


def get_rss_mb() -> float:
    return round(psutil.Process(os.getpid()).memory_info().rss / (1024.0 * 1024.0), 2)


def get_telemetry(device_str: str, dtype_str: str) -> Dict[str, Any]:
    is_cuda = (device_str == "cuda") and torch.cuda.is_available()
    peak_ram = get_rss_mb()
    return {
        "device": "cuda" if is_cuda else "cpu",
        "dtype": dtype_str if is_cuda else "fp32",
        "gpu_name": torch.cuda.get_device_name(0) if is_cuda else "cpu",
        "peak_ram_mb": peak_ram,
        "peak_rss_mb": peak_ram,
        "peak_vram_allocated_mb": round(torch.cuda.max_memory_allocated() / (1024.0 ** 2), 2) if is_cuda else 0.0,
        "peak_vram_reserved_mb": round(torch.cuda.max_memory_reserved() / (1024.0 ** 2), 2) if is_cuda else 0.0,
    }


def open_atomic_tmp(out_path: Path) -> Path:
    return Path(str(out_path) + ".tmp")


def commit_atomic_jsonl(tmp_path: Path, out_path: Path) -> str:
    os.replace(tmp_path, out_path)
    return write_sha256(out_path)


def infer_patcher_tier(reason: str) -> int:
    r = (reason or "").lower()
    if "structured patch" in r:
        return 1
    if "fenced json" in r:
        return 2
    if "curly-brace" in r or "sanitized newline" in r:
        return 3
    return 4


def write_sha256(jsonl_path: Path) -> str:
    h = hashlib.sha256()
    with open(jsonl_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    digest = h.hexdigest()
    sha_path = Path(str(jsonl_path) + ".sha256")
    sha_path.write_text(f"{digest}  {jsonl_path.name}\n", encoding="utf-8")
    return digest


async def run_single_generative_query(
    engine: HuggingFaceEngine,
    query_item: Dict[str, str],
    model_a: str,
    model_b: str,
    exp_id: str,
    temperature: float,
    enable_evidence: bool = True,
    use_controller: bool = True,
    strict_json: bool = False,
    tau_sup: float = -2.1,
    tau_contra: float = -5.8,
    max_rounds: int = 3,
) -> Dict[str, Any]:
    prompt = query_item["query"]
    reference = query_item["reference"]
    t_start = time.perf_counter()
    peak_rss = get_rss_mb()

    analysis = QueryAnalyzer.analyze(prompt, model_a=model_a, model_b=model_b)
    storage = InMemoryStorage()
    state = storage.init_session(f"{exp_id}_{query_item['id']}", initial_text="")
    ledger = EvidenceLedger()
    controller = AdaptiveController(
        max_rounds=max_rounds,
        complexity_threshold=0.45 if use_controller else 0.0,
        stagnation_diff_threshold=0.04,
        stagnation_patience=2,
    )

    system_prompt = (
        "You are an expert AI collaborating on a shared evolving answer. "
        "Instead of rewriting everything, output a structured JSON patch modifying the draft.\n"
        "JSON Schema:\n"
        "{\n"
        '  "section_id": "overview|methodology|limitations|conclusion",\n'
        '  "operation": "update|append|delete|replace_all",\n'
        '  "content": "new or refined content text...",\n'
        '  "reason": "why this change improves accuracy, clarity, or depth",\n'
        '  "confidence": 0.85\n'
        "}\n"
        "Only return valid JSON or markdown enclosed JSON."
    )

    turn_trace: List[Dict[str, Any]] = []
    total_in_tokens = 0
    total_out_tokens = 0
    patch_crashes = 0
    early_stopped = False
    halt_reason = "normal_completion"

    if exp_id == "E3":
        # Isolated parallel ensemble: Model A and Model B run independently with no shared workspace
        outputs = []
        for idx, m in enumerate([model_a, model_b], 1):
            user_prompt = f"Original User Question: {prompt}\n\nProvide a clear, accurate response."
            msgs = [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}]
            in_tok = math.ceil((len(system_prompt) + len(user_prompt)) / 4.0)
            raw_resp = await engine.chat(model=m, messages=msgs, temperature=temperature)
            out_tok = math.ceil(len(raw_resp) / 4.0)
            total_in_tokens += in_tok
            total_out_tokens += out_tok
            peak_rss = max(peak_rss, get_rss_mb())
            patch = ResilientPatcher.parse_patch(raw_resp, fallback_model=m)
            outputs.append(patch.content)
            turn_trace.append({
                "round": idx,
                "model": m,
                "raw_response": raw_resp,
                "patcher_tier": infer_patcher_tier(patch.reason),
                "section_id": patch.section_id,
                "operation": patch.operation,
                "diff_ratio": 1.0,
                "claims_extracted": 0,
                "claim_scores": [],
                "halt_reason": "isolated_turn",
            })
        final_output = "\n\n".join(o for o in outputs if o).strip()
        halt_reason = "isolated_ensemble_complete"
    else:
        is_solo = exp_id in {"E1", "E2", "E5"}
        is_fast_path = (not is_solo) and use_controller and controller.should_fast_path_single_model(analysis)
        target_rounds = 1 if (is_solo or is_fast_path) else max_rounds
        current_model = model_a if is_solo else analysis.recommended_primary_model

        for r in range(1, target_rounds + 1):
            cur_txt = state.full_text if state.full_text.strip() else "(Empty draft - generate initial response)"
            user_prompt = (
                f"Original User Question: {prompt}\n\n"
                f"Current Draft (v{state.version}):\n{cur_txt}\n\n"
                f"Critically refine and enhance the draft. Fix any inaccuracies, add missing depth or caveats, and output your JSON patch."
            )
            msgs = [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}]
            in_tok = math.ceil((len(system_prompt) + len(user_prompt)) / 4.0)
            raw_resp = await engine.chat(model=current_model, messages=msgs, temperature=temperature)
            out_tok = math.ceil(len(raw_resp) / 4.0)
            total_in_tokens += in_tok
            total_out_tokens += out_tok
            peak_rss = max(peak_rss, get_rss_mb())

            if strict_json:
                try:
                    parsed = json.loads(raw_resp.strip())
                    if not isinstance(parsed, dict) or "content" not in parsed:
                        raise ValueError("Missing content key")
                    patch = ResilientPatcher.parse_patch(raw_resp, fallback_model=current_model)
                    tier = 1
                except Exception:
                    patch_crashes += 1
                    turn_trace.append({
                        "round": r,
                        "model": current_model,
                        "raw_response": raw_resp,
                        "patcher_tier": 0,
                        "section_id": "error",
                        "operation": "strict_json_fail",
                        "diff_ratio": 0.0,
                        "claims_extracted": 0,
                        "claim_scores": [],
                        "halt_reason": "strict_json_parse_crash",
                    })
                    halt_reason = "strict_json_parse_crash"
                    break
            else:
                patch = ResilientPatcher.parse_patch(raw_resp, fallback_model=current_model)
                tier = infer_patcher_tier(patch.reason)

            patch.model = current_model
            state, last_diff = ResilientPatcher.apply_patch(state, patch)
            storage.save_state(state, patch)

            claim_scores: List[Dict[str, Any]] = []
            new_claims = []
            if enable_evidence:
                new_claims = ledger.extract_claims(state.full_text, source_model=current_model, version=state.version)
                for c in ledger.get_unverified_claims():
                    ll = engine.compute_log_likelihood(model_b, f"Question: {prompt}\nFact: ", c.statement)
                    tok_count = max(1, len(c.statement.split()))
                    norm_ll = round(ll / tok_count, 4)
                    if norm_ll >= tau_sup:
                        status = "supported"
                    elif norm_ll <= tau_contra:
                        status = "contradicted"
                    else:
                        status = "unverified"
                    ledger.verify_claim(c.claim_id, status=status, confidence=max(0.0, min(1.0, math.exp(norm_ll))))
                    claim_scores.append({"statement": c.statement, "log_p_mb": norm_ll, "status": status})

            turn_halt = "continue"
            if is_solo:
                turn_halt = f"solo_{exp_id}_complete"
                halt_reason = turn_halt
            elif is_fast_path:
                turn_halt = f"fast_path (C={analysis.complexity_score:.3f})"
                halt_reason = turn_halt
                early_stopped = True
            elif use_controller:
                should_stop, stop_reason, _ = controller.evaluate_stopping(
                    current_round=r,
                    c_score=analysis.complexity_score,
                    last_diff=last_diff,
                    state=state,
                    ledger=ledger,
                    last_patch=patch,
                )
                if should_stop:
                    turn_halt = stop_reason
                    halt_reason = stop_reason
                    if r < target_rounds:
                        early_stopped = True

            turn_trace.append({
                "round": r,
                "model": current_model,
                "raw_response": raw_resp,
                "patcher_tier": tier,
                "section_id": patch.section_id,
                "operation": patch.operation,
                "diff_ratio": round(last_diff, 4),
                "claims_extracted": len(new_claims),
                "claim_scores": claim_scores,
                "halt_reason": turn_halt,
            })

            if turn_halt != "continue":
                break
            current_model = controller.select_next_model(current_model, model_a, model_b)

        final_output = state.full_text

    sync_device(engine.device or "cpu")
    wall_time_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
    telemetry = get_telemetry(engine.device or "cpu", engine.dtype)
    peak_ram = max(peak_rss, telemetry["peak_ram_mb"])
    all_claims = ledger.get_all_claims()
    if patch_crashes > 0 or not enable_evidence:
        hallucination_rate = None
        claim_accuracy = None
    elif all_claims:
        supported_cnt = sum(1 for c in all_claims if c.verification_status == "supported")
        contradicted_cnt = sum(1 for c in all_claims if c.verification_status == "contradicted")
        hallucination_rate = round(contradicted_cnt / len(all_claims) * 100.0, 2)
        claim_accuracy = round(supported_cnt / len(all_claims) * 100.0, 2)
    else:
        hallucination_rate = 0.0
        claim_accuracy = 100.0

    return {
        "sample_id": query_item["id"],
        "category": query_item["category"],
        "prompt": prompt,
        "reference": reference,
        "device": telemetry["device"],
        "dtype": telemetry["dtype"],
        "gpu_name": telemetry["gpu_name"],
        "peak_ram_mb": peak_ram,
        "peak_vram_allocated_mb": telemetry["peak_vram_allocated_mb"],
        "peak_vram_reserved_mb": telemetry["peak_vram_reserved_mb"],
        "turn_trace": turn_trace,
        "final_output": final_output,
        "halt_reason": halt_reason,
        "metrics": {
            "f1_score": compute_token_f1(final_output, reference),
            "rouge_l": compute_rouge_l(final_output, reference),
            "bleu_1": compute_bleu_1(final_output, reference),
            "rounds_executed": len(turn_trace),
            "early_stopped": early_stopped,
            "patch_crashes": patch_crashes,
            "claims_total": len(all_claims),
            "hallucination_rate": hallucination_rate,
            "claim_accuracy": claim_accuracy,
            "input_tokens": total_in_tokens,
            "output_tokens": total_out_tokens,
            "total_tokens": total_in_tokens + total_out_tokens,
            "wall_time_ms": wall_time_ms,
            "peak_rss_mb": peak_ram,
            "peak_ram_mb": peak_ram,
            "peak_vram_allocated_mb": telemetry["peak_vram_allocated_mb"],
            "peak_vram_reserved_mb": telemetry["peak_vram_reserved_mb"],
        },
    }


def run_block_smoke(args: argparse.Namespace, out_path: Path) -> None:
    from eval.verify_checkpoints import audit as verify_audit, MODELS_TO_VERIFY
    verify_audit(offline=True)
    engine = HuggingFaceEngine(device=args.device, dtype=args.dtype)
    records = []
    for item in MODELS_TO_VERIFY:
        m_id = item["id"]
        engine._models.clear()
        engine._tokenizers.clear()
        gc.collect()
        if args.device == "cuda" and torch.cuda.is_available():
            torch.cuda.empty_cache()
        reset_peak_vram(args.device)
        t0 = time.perf_counter()
        out = asyncio.run(engine.chat(m_id, [{"role": "user", "content": "Explain optical flow briefly."}], temperature=0.0))
        sync_device(args.device)
        wall_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        telemetry = get_telemetry(args.device, args.dtype)
        records.append({
            "block": "smoke",
            "model": m_id,
            "set": item["set"],
            "role": item["role"],
            "output": out,
            "wall_time_ms": wall_ms,
            **telemetry,
        })
    tmp_path = open_atomic_tmp(out_path)
    with open(tmp_path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")
        f.flush()
        os.fsync(f.fileno())
    commit_atomic_jsonl(tmp_path, out_path)


def run_block_e1_e5(args: argparse.Namespace, out_path: Path) -> None:
    set_all_seeds(args.seed)
    reset_peak_vram(args.device)
    mset = get_model_set(args.track)
    exp_map = {
        "E1": (mset.small_a.hf_id, mset.small_a.hf_id),
        "E2": (mset.small_b.hf_id, mset.small_b.hf_id),
        "E3": (mset.small_a.hf_id, mset.small_b.hf_id),
        "E4": (mset.small_a.hf_id, mset.small_b.hf_id),
        "E5": (mset.large.hf_id, mset.large.hf_id),
    }
    model_a, model_b = exp_map[args.exp_id]
    temperature = 0.0 if args.seed == 0 else 0.2
    engine = HuggingFaceEngine(device=args.device, dtype=args.dtype)
    queries = GENERATIVE_BENCHMARK_QUERIES[: args.num_queries]

    tmp_path = open_atomic_tmp(out_path)
    with open(tmp_path, "w", encoding="utf-8") as f:
        for idx, q in enumerate(queries, 1):
            rec = asyncio.run(
                run_single_generative_query(
                    engine=engine,
                    query_item=q,
                    model_a=model_a,
                    model_b=model_b,
                    exp_id=args.exp_id,
                    temperature=temperature,
                    enable_evidence=(args.exp_id == "E4"),
                    use_controller=(args.exp_id == "E4"),
                )
            )
            rec["block"] = "e1_e5"
            rec["track"] = args.track
            rec["experiment_id"] = args.exp_id
            rec["seed"] = args.seed
            rec["temperature"] = temperature
            rec["sample_idx"] = idx
            f.write(json.dumps(rec) + "\n")
            f.flush()
        os.fsync(f.fileno())
    commit_atomic_jsonl(tmp_path, out_path)


def run_block_common(args: argparse.Namespace, out_path: Path) -> None:
    engine = HuggingFaceEngine(device=args.device, dtype=args.dtype)
    suite = ComprehensiveBenchmarkEvaluator(engine=engine)
    models = [
        "EleutherAI/pythia-14m",
        "EleutherAI/pythia-31m",
        "EleutherAI/pythia-70m",
        "BabyLM-community/babylm-baseline-10m-gpt-bert-causal-focus",
        "BabyLM-community/babylm-baseline-10m-gpt-bert-mixed",
        "BabyLM-community/babylm-baseline-100m-gpt-bert-causal-focus",
        "StentorLabs/Stentor2-12M",
        "StentorLabs/Stentor2-30M",
    ]

    tmp_path = open_atomic_tmp(out_path)
    with open(tmp_path, "w", encoding="utf-8") as f:
        for m in models:
            print(f"[Common Suite] Evaluating {m} on {args.device} ({args.dtype})...")
            engine._models.clear()
            engine._tokenizers.clear()
            gc.collect()
            if args.device == "cuda" and torch.cuda.is_available():
                torch.cuda.empty_cache()
            reset_peak_vram(args.device)

            task_calls = [
                ("piqa", len(COMMON_PIQA_DATA), lambda: suite.evaluate_piqa(m, COMMON_PIQA_DATA)),
                ("arc_challenge", len(COMMON_ARC_CHALLENGE_DATA), lambda: suite.evaluate_multiple_choice(m, COMMON_ARC_CHALLENGE_DATA)),
                ("winogrande", len(COMMON_WINOGRANDE_DATA), lambda: suite.evaluate_winogrande(m, COMMON_WINOGRANDE_DATA)),
                ("lambada", len(SET1_LAMBADA_DATA), lambda: suite.evaluate_lambada(m, SET1_LAMBADA_DATA)),
                ("cola", len(SET2_COLA_DATA), lambda: suite.evaluate_cola(m, SET2_COLA_DATA)),
                ("boolq", len(SET2_BOOLQ_DATA), lambda: suite.evaluate_boolq(m, SET2_BOOLQ_DATA)),
                ("sciq", len(SET3_SCIQ_DATA), lambda: suite.evaluate_multiple_choice(m, SET3_SCIQ_DATA)),
                ("openbookqa", len(SET3_OPENBOOKQA_DATA), lambda: suite.evaluate_multiple_choice(m, SET3_OPENBOOKQA_DATA)),
                ("the_pile_bpb", 1, lambda: suite.evaluate_lm_ppl_and_bpb(m, SET1_PILE_HELD_OUT_SAMPLE)),
                ("babylm_dev_bpb", 1, lambda: suite.evaluate_lm_ppl_and_bpb(m, SET2_BABYLM_DEV_SAMPLE)),
                ("pg19_bpb", 1, lambda: suite.evaluate_lm_ppl_and_bpb(m, SET3_PG19_SAMPLE)),
            ]
            for task_name, n_items, fn in task_calls:
                t0 = time.perf_counter()
                res = fn()
                sync_device(args.device)
                wall_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                telemetry = get_telemetry(args.device, args.dtype)
                rec = {
                    "block": "common",
                    "model": m,
                    "task": task_name,
                    "n_evaluated": n_items,
                    "result": res,
                    "wall_time_ms": wall_ms,
                    **telemetry,
                }
                f.write(json.dumps(rec) + "\n")
                f.flush()
        os.fsync(f.fileno())
    commit_atomic_jsonl(tmp_path, out_path)


def run_block_ablation(args: argparse.Namespace, out_path: Path) -> None:
    set_all_seeds(args.seed)
    reset_peak_vram(args.device)
    mset = get_model_set("pythia")
    engine = HuggingFaceEngine(device=args.device, dtype=args.dtype)
    queries = GENERATIVE_BENCHMARK_QUERIES[: args.num_queries]
    temperature = 0.0 if args.seed == 0 else 0.2

    enable_evidence = args.ablation_mode != "no_ledger"
    use_controller = args.ablation_mode != "no_controller"
    strict_json = args.ablation_mode == "strict_json"
    tau_sup = args.tau_sup

    tmp_path = open_atomic_tmp(out_path)
    with open(tmp_path, "w", encoding="utf-8") as f:
        for idx, q in enumerate(queries, 1):
            rec = asyncio.run(
                run_single_generative_query(
                    engine=engine,
                    query_item=q,
                    model_a=mset.small_a.hf_id,
                    model_b=mset.small_b.hf_id,
                    exp_id="E4",
                    temperature=temperature,
                    enable_evidence=enable_evidence,
                    use_controller=use_controller,
                    strict_json=strict_json,
                    tau_sup=tau_sup,
                )
            )
            rec["block"] = "ablation"
            rec["ablation_mode"] = args.ablation_mode
            rec["tau_sup"] = tau_sup
            rec["seed"] = args.seed
            rec["temperature"] = temperature
            rec["sample_idx"] = idx
            f.write(json.dumps(rec) + "\n")
            f.flush()
        os.fsync(f.fileno())
    commit_atomic_jsonl(tmp_path, out_path)


def run_block_systems(args: argparse.Namespace, out_path: Path) -> None:
    if args.device == "cpu":
        torch.set_num_threads(args.threads)
    engine = HuggingFaceEngine(
        device=args.device,
        force_use_cache=(args.kv_cache == 1),
        dtype=args.dtype,
    )
    if args.device == "cpu":
        torch.set_num_threads(args.threads)
    model_id = "EleutherAI/pythia-14m"
    queries = [GENERATIVE_BENCHMARK_QUERIES[i % len(GENERATIVE_BENCHMARK_QUERIES)] for i in range(args.num_queries + 5)]
    assert len(queries[5:]) == args.num_queries

    # 5 warm-up queries
    for q in queries[:5]:
        asyncio.run(engine.chat(model_id, [{"role": "user", "content": q["query"]}], temperature=0.0))
    sync_device(args.device)
    reset_peak_vram(args.device)

    tmp_path = open_atomic_tmp(out_path)
    with open(tmp_path, "w", encoding="utf-8") as f:
        for idx, q in enumerate(queries[5:], 1):
            t0 = time.perf_counter()
            out = asyncio.run(engine.chat(model_id, [{"role": "user", "content": q["query"]}], temperature=0.0))
            sync_device(args.device)
            lat_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            telemetry = get_telemetry(args.device, args.dtype)
            rec = {
                "block": "systems",
                "model": model_id,
                "threads": args.threads,
                "kv_cache": bool(args.kv_cache),
                "sample_idx": idx,
                "sample_id": q["id"],
                "output_chars": len(out),
                "wall_time_ms": lat_ms,
                **telemetry,
            }
            f.write(json.dumps(rec) + "\n")
            f.flush()
        os.fsync(f.fileno())
    commit_atomic_jsonl(tmp_path, out_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="CoDraft+ Subprocess-Isolated Evaluation Worker")
    parser.add_argument("--block", required=True, choices=["smoke", "e1_e5", "common", "ablation", "systems"])
    parser.add_argument("--out", required=True, help="Output JSONL path")
    parser.add_argument("--device", default="cuda", choices=["cuda", "cpu"])
    parser.add_argument("--dtype", default="fp32", choices=["fp32", "fp16"])
    parser.add_argument("--force", action="store_true", help="Overwrite existing output JSONL")
    parser.add_argument("--track", default="pythia", choices=list(MODEL_SETS.keys()))
    parser.add_argument("--exp-id", default="E4", choices=["E1", "E2", "E3", "E4", "E5"])
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--num-queries", type=int, default=50)
    parser.add_argument("--ablation-mode", default="baseline", choices=["baseline", "no_ledger", "no_controller", "strict_json", "tau_sup_sweep"])
    parser.add_argument("--tau-sup", type=float, default=-2.1)
    parser.add_argument("--threads", type=int, default=12)
    parser.add_argument("--kv-cache", type=int, default=1, choices=[0, 1])
    args = parser.parse_args()

    if args.device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA requested (--device cuda) but torch.cuda.is_available() is False.")

    out_path = Path(args.out)
    if out_path.exists() and not args.force:
        raise FileExistsError(f"Output file already exists: {out_path}. Pass --force to overwrite.")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if args.block == "smoke":
        run_block_smoke(args, out_path)
    elif args.block == "e1_e5":
        run_block_e1_e5(args, out_path)
    elif args.block == "common":
        run_block_common(args, out_path)
    elif args.block == "ablation":
        run_block_ablation(args, out_path)
    elif args.block == "systems":
        run_block_systems(args, out_path)


if __name__ == "__main__":
    main()
