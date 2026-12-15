"""Zero-skip, subprocess-isolated master runner for all 5 evaluation blocks in CoDraft+."""

import os
import sys
import json
import time
import hashlib
import argparse
import subprocess
from pathlib import Path
from typing import List, Dict

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKER_PATH = REPO_ROOT / "eval" / "run_worker.py"


def verify_sha256(jsonl_path: Path) -> bool:
    sha_path = Path(str(jsonl_path) + ".sha256")
    if not jsonl_path.exists() or not sha_path.exists():
        return False
    try:
        expected = sha_path.read_text(encoding="utf-8").strip().split()[0]
        h = hashlib.sha256()
        with open(jsonl_path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest() == expected
    except Exception:
        return False


def run_job(job_name: str, worker_args: List[str], out_path: Path, no_skip: bool = False) -> None:
    if (not no_skip) and verify_sha256(out_path):
        print(f"[SKIP - VERIFIED] {job_name} -> {out_path.name}")
        return

    print(f"\n[RUN] {job_name} -> {out_path.name}")
    env = os.environ.copy()
    env["TF_ENABLE_ONEDNN_OPTS"] = "0"
    env["PYTHONUNBUFFERED"] = "1"
    env["TRANSFORMERS_OFFLINE"] = "1"
    env["HF_HUB_OFFLINE"] = "1"
    if "--block" in worker_args and worker_args[worker_args.index("--block") + 1] == "common":
        env.pop("PYTORCH_CUDA_ALLOC_CONF", None)
    else:
        env.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    extra_flags = ["--force"] if no_skip else []
    cmd = [sys.executable, "-u", str(WORKER_PATH), *worker_args, *extra_flags, "--out", str(out_path)]
    t0 = time.perf_counter()
    subprocess.run(cmd, cwd=str(REPO_ROOT), env=env, check=True)
    dt = time.perf_counter() - t0
    if not verify_sha256(out_path):
        raise RuntimeError(f"Checksum verification failed after running {job_name}")
    print(f"[DONE] {job_name} ({dt:.1f}s, SHA-256 verified)")


def main() -> None:
    parser = argparse.ArgumentParser(description="CoDraft+ Subprocess-Isolated Master Evaluation Runner")
    parser.add_argument("--run-dir", default=None, help="Existing run directory, or auto-create runs/gpu_full_<ts>")
    parser.add_argument("--device", default="cuda", choices=["cuda", "cpu"], help="Target compute device")
    parser.add_argument("--dtype", default="fp32", choices=["fp32", "fp16"], help="Model precision on GPU")
    parser.add_argument("--no-skip", action="store_true", help="Disable checksum skipping and pass --force everywhere")
    parser.add_argument("--num-queries", type=int, default=50, help="Queries for Pythia/BabyLM/Stentor2/Ablations")
    parser.add_argument("--babylm-queries", type=int, default=50, help="Queries for Set 2 BabyLM")
    parser.add_argument("--systems-queries", type=int, default=100, help="Timed queries for Block 5 systems profiling")
    parser.add_argument("--blocks", nargs="+", default=["1", "2", "3", "4", "5"], help="Blocks to run (1..5)")
    args = parser.parse_args()

    if args.run_dir:
        run_dir = Path(args.run_dir)
    else:
        ts = time.strftime("%Y%m%d_%H%M%S")
        prefix = "gpu_full" if args.device == "cuda" else "cpu_full"
        run_dir = REPO_ROOT / "runs" / f"{prefix}_{ts}"
    raw_dir = run_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    print(f"Master Run Directory: {run_dir} (device={args.device}, dtype={args.dtype}, no_skip={args.no_skip})")

    block_timings: Dict[str, float] = {}
    expected_files: List[str] = []

    # Block 1: Smoke & Sanity
    if "1" in args.blocks:
        t_b = time.perf_counter()
        out_f = raw_dir / "smoke_check.jsonl"
        expected_files.append(out_f.name)
        run_job(
            "Block 1: Smoke & Checkpoint Sanity",
            ["--block", "smoke", "--device", args.device, "--dtype", args.dtype],
            out_f,
            no_skip=args.no_skip,
        )
        block_timings["block_1_smoke_s"] = round(time.perf_counter() - t_b, 2)
        print(f"[BLOCK 1 COMPLETE] Wall-clock: {block_timings['block_1_smoke_s']}s")

    # Block 2: Core E1-E5 across Sets 1, 2, 3 (N=50 x 4 seeds: 0, 42, 123, 456)
    if "2" in args.blocks:
        t_b = time.perf_counter()
        seeds = [0, 42, 123, 456]
        for track, set_tag, exps, n_q in [
            ("pythia", "set1", ["E1", "E2", "E3", "E4", "E5"], args.num_queries),
            ("babylm", "set2", ["E1", "E2", "E3", "E4", "E5"], args.babylm_queries),
            ("stentor2", "set3", ["E1", "E2", "E3", "E4"], args.num_queries),
        ]:
            for exp_id in exps:
                for s in seeds:
                    out_file = raw_dir / f"{set_tag}_{exp_id.lower()}_seed{s}.jsonl"
                    expected_files.append(out_file.name)
                    run_job(
                        f"Block 2: {track} {exp_id} seed={s} (N={n_q})",
                        [
                            "--block", "e1_e5",
                            "--device", args.device,
                            "--dtype", args.dtype,
                            "--track", track,
                            "--exp-id", exp_id,
                            "--seed", str(s),
                            "--num-queries", str(n_q),
                        ],
                        out_file,
                        no_skip=args.no_skip,
                    )
        block_timings["block_2_e1_e5_s"] = round(time.perf_counter() - t_b, 2)
        print(f"[BLOCK 2 COMPLETE] Wall-clock: {block_timings['block_2_e1_e5_s']}s")

    # Block 3: Common Benchmarks (N>=100 per task across 8 models + BPB)
    if "3" in args.blocks:
        t_b = time.perf_counter()
        out_f = raw_dir / "common_benchmarks.jsonl"
        expected_files.append(out_f.name)
        run_job(
            "Block 3: Common Benchmarks + BPB",
            ["--block", "common", "--device", args.device, "--dtype", args.dtype],
            out_f,
            no_skip=args.no_skip,
        )
        block_timings["block_3_common_s"] = round(time.perf_counter() - t_b, 2)
        print(f"[BLOCK 3 COMPLETE] Wall-clock: {block_timings['block_3_common_s']}s")

    # Block 4: Real Ablations on Set 1 (Pythia) across all 4 seeds (0, 42, 123, 456), N=50
    if "4" in args.blocks:
        t_b = time.perf_counter()
        ablations: List[Dict[str, str]] = [
            {"name": "no_ledger", "mode": "no_ledger", "tau": "-2.1"},
            {"name": "no_controller", "mode": "no_controller", "tau": "-2.1"},
            {"name": "strict_json", "mode": "strict_json", "tau": "-2.1"},
            {"name": "tau_sup_m1.5", "mode": "tau_sup_sweep", "tau": "-1.5"},
            {"name": "tau_sup_m2.1", "mode": "tau_sup_sweep", "tau": "-2.1"},
            {"name": "tau_sup_m3.0", "mode": "tau_sup_sweep", "tau": "-3.0"},
        ]
        for ab in ablations:
            for s in [0, 42, 123, 456]:
                out_f = raw_dir / f"ablation_{ab['name']}_seed{s}.jsonl"
                expected_files.append(out_f.name)
                run_job(
                    f"Block 4: Ablation {ab['name']} seed={s} (N={args.num_queries})",
                    [
                        "--block", "ablation",
                        "--device", args.device,
                        "--dtype", args.dtype,
                        "--ablation-mode", ab["mode"],
                        "--tau-sup", ab["tau"],
                        "--seed", str(s),
                        "--num-queries", str(args.num_queries),
                    ],
                    out_f,
                    no_skip=args.no_skip,
                )
        block_timings["block_4_ablation_s"] = round(time.perf_counter() - t_b, 2)
        print(f"[BLOCK 4 COMPLETE] Wall-clock: {block_timings['block_4_ablation_s']}s")

    # Block 5: Systems Profiling (CUDA vs CPU, KV-cache ON vs OFF, 100 queries after 5 warm-up)
    if "5" in args.blocks:
        t_b = time.perf_counter()
        cpu_threads = os.cpu_count() or 12
        if args.device == "cuda":
            for kv in [1, 0]:
                out_f = raw_dir / f"systems_cuda_kv{kv}.jsonl"
                expected_files.append(out_f.name)
                run_job(
                    f"Block 5: Systems CUDA KV={kv} (N={args.systems_queries})",
                    [
                        "--block", "systems",
                        "--device", "cuda",
                        "--dtype", args.dtype,
                        "--kv-cache", str(kv),
                        "--num-queries", str(args.systems_queries),
                    ],
                    out_f,
                    no_skip=args.no_skip,
                )
        for kv in [1, 0]:
            out_f = raw_dir / f"systems_cpu_kv{kv}_t{cpu_threads}.jsonl"
            expected_files.append(out_f.name)
            run_job(
                f"Block 5: Systems CPU KV={kv} threads={cpu_threads} (N={args.systems_queries})",
                [
                    "--block", "systems",
                    "--device", "cpu",
                    "--dtype", "fp32",
                    "--kv-cache", str(kv),
                    "--threads", str(cpu_threads),
                    "--num-queries", str(args.systems_queries),
                ],
                out_f,
                no_skip=args.no_skip,
            )
        block_timings["block_5_systems_s"] = round(time.perf_counter() - t_b, 2)
        print(f"[BLOCK 5 COMPLETE] Wall-clock: {block_timings['block_5_systems_s']}s")

    manifest_path = run_dir / "run_manifest.json"
    existing_manifest = {}
    if manifest_path.exists():
        try:
            existing_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            existing_manifest = {}

    merged_files = list(existing_manifest.get("expected_files", []))
    for f in expected_files:
        if f not in merged_files:
            merged_files.append(f)
    merged_blocks = list(existing_manifest.get("blocks", []))
    for b in args.blocks:
        if b not in merged_blocks:
            merged_blocks.append(b)
    merged_timings = dict(existing_manifest.get("block_timings_s", {}))
    merged_timings.update(block_timings)

    manifest = {
        "run_dir": str(run_dir),
        "device": args.device,
        "dtype": args.dtype,
        "no_skip": args.no_skip,
        "blocks": merged_blocks,
        "expected_files": merged_files,
        "block_timings_s": merged_timings,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nAll requested blocks finished cleanly in: {run_dir}")


if __name__ == "__main__":
    main()
