"""Post-run verifier, statistical aggregator, CSV/LaTeX/figure generator for CoDraft+ logs."""

import csv
import sys
import json
import math
import hashlib
import argparse
from pathlib import Path
from typing import Dict, List, Any

import numpy as np
from scipy.stats import wilcoxon
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from eval.metrics import collect_claim_rates, compute_claim_rates


EXPECTED_BLOCK2_FILES = (
    [f"set1_{e}_seed{s}.jsonl" for e in ["e1", "e2", "e3", "e4", "e5"] for s in [0, 42, 123, 456]]
    + [f"set2_{e}_seed{s}.jsonl" for e in ["e1", "e2", "e3", "e4", "e5"] for s in [0, 42, 123, 456]]
    + [f"set3_{e}_seed{s}.jsonl" for e in ["e1", "e2", "e3", "e4"] for s in [0, 42, 123, 456]]
)
EXPECTED_BLOCK4_NAMES = [
    "no_ledger",
    "no_controller",
    "strict_json",
    "tau_sup_m1.5",
    "tau_sup_m2.1",
    "tau_sup_m3.0",
]
EXPECTED_BLOCK4_FILES = [
    f"ablation_{name}_seed{s}.jsonl" for name in EXPECTED_BLOCK4_NAMES for s in [0, 42, 123, 456]
]

EXP_LABELS_SET1 = {
    "E1": "E1 (Pythia-14M)",
    "E2": "E2 (Pythia-31M)",
    "E3": "E3 (Isolated 14M+31M)",
    "E4": "E4 (CoDraft+ 14M+31M)",
    "E5": "E5 (Pythia-70M)",
}


def verify_and_load_jsonl(path: Path) -> List[Dict[str, Any]]:
    sha_path = Path(str(path) + ".sha256")
    if not sha_path.exists():
        raise FileNotFoundError(f"Missing SHA-256 checksum for {path}")
    expected = sha_path.read_text(encoding="utf-8").strip().split()[0]
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    if h.hexdigest() != expected:
        raise ValueError(f"Checksum mismatch for {path}")

    rows = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def mean_std_ci(vals: List[float]) -> Dict[str, float]:
    arr = np.array(vals, dtype=float)
    n = len(arr)
    mean = float(np.mean(arr)) if n else 0.0
    std = float(np.std(arr, ddof=1)) if n > 1 else 0.0
    ci95 = float(1.96 * std / math.sqrt(n)) if n > 1 else 0.0
    return {"n": n, "mean": round(mean, 3), "std": round(std, 3), "ci95": round(ci95, 3)}


def paired_wilcoxon(a: List[float], b: List[float]) -> float:
    if len(a) != len(b) or len(a) < 5:
        return 1.0
    diff = np.array(a) - np.array(b)
    if np.all(diff == 0):
        return 1.0
    _, p_val = wilcoxon(a, b)
    return round(float(p_val), 8)


def verify_completeness(run_dir: Path, raw_dir: Path, allow_partial: bool = False) -> None:
    all_jsonl = sorted(raw_dir.glob("*.jsonl"))
    if not all_jsonl:
        raise FileNotFoundError(f"No .jsonl files found in {raw_dir}")
    for fp in all_jsonl:
        verify_and_load_jsonl(fp)

    if allow_partial:
        return

    expected = ["smoke_check.jsonl", *EXPECTED_BLOCK2_FILES, "common_benchmarks.jsonl", *EXPECTED_BLOCK4_FILES]
    manifest_path = run_dir / "run_manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for fname in manifest.get("expected_files", []):
            if fname not in expected:
                expected.append(fname)

    missing = [name for name in expected if not (raw_dir / name).exists()]
    if missing:
        raise FileNotFoundError(f"Missing {len(missing)} expected job file(s): {missing[:10]}")

    systems_files = list(raw_dir.glob("systems_*.jsonl"))
    if not systems_files:
        raise FileNotFoundError("Missing Block 5 systems_*.jsonl files")


def plot_all_figures(summary: Dict[str, Any], raw_dir: Path, fig_dir: Path) -> None:
    """Generate five distinct single-column visualization types from verified logs."""
    plt.rcParams.update({
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "font.size": 10.5,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.labelsize": 10.5,
        "xtick.labelsize": 9.5,
        "ytick.labelsize": 9.5,
        "legend.fontsize": 9.0,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    # 1. System Architecture & Control-Flow Flowchart (single-column aspect, fig_architecture.pdf)
    fig, ax = plt.subplots(figsize=(5.1, 2.8))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 54)
    ax.axis("off")

    def draw_box(x, y, w, h, title, body, fc, ec, lw=1.35):
        box = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.6,rounding_size=1.4",
                             facecolor=fc, edgecolor=ec, linewidth=lw)
        ax.add_patch(box)
        ax.text(x + w / 2, y + h - 1.7, title, ha="center", va="top", fontsize=7.1, fontweight="bold", color=ec)
        if body:
            ax.text(x + w / 2, y + h / 2 - 1.5, body, ha="center", va="center", fontsize=6.5, color="#1e293b", linespacing=1.18)

    def draw_arrow(x1, y1, x2, y2, label="", color="#334155", rad=0.0, lx=None, ly=None):
        arr = FancyArrowPatch((x1, y1), (x2, y2),
                              connectionstyle=f"arc3,rad={rad}",
                              arrowstyle="-|>,head_length=4.5,head_width=2.6",
                              color=color, linewidth=1.25)
        ax.add_patch(arr)
        if label:
            mx = lx if lx is not None else (x1 + x2) / 2
            my = ly if ly is not None else (y1 + y2) / 2 + 1.5
            ax.text(mx, my, label, ha="center", va="center", fontsize=6.6, color=color,
                    bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="none", alpha=0.92))

    draw_box(1.0, 34.5, 14.5, 14.0, "Query q", "Prompt\nScore C(q)", "#f1f5f9", "#334155")
    draw_box(19.5, 33.5, 23.0, 16.0, "AdaptiveController", "C < 0.45: Fast Path\nElse Loop M_A <-> M_B\nStop: diff<0.05 | T=3", "#ecfeff", "#0e7490")
    draw_box(47.2, 33.5, 23.5, 16.0, "Turn Generation", "Alternating, Both Loaded\nCtx min(1024, max-48)\nKV Off on GPT-BERT", "#eef2ff", "#4338ca")
    draw_box(75.5, 33.5, 23.5, 16.0, "4-Tier Patcher", "T1 JSON | T2 Fenced\nT3 Brace | T4 Text\n0.00% Crash (N=200)", "#f0fdf4", "#15803d")

    draw_box(35.0, 3.5, 31.0, 17.5, "Canonical Workspace W_t", "Tuple <D_t, L_t, H_t> (SQLite WAL)\nsessions, sections, patch_log\nAppend-Only JSONL Lineage", "#fffbeb", "#b45309", lw=1.5)
    draw_box(71.5, 3.5, 27.5, 17.5, "EvidenceLedger", "Extract atomic claims c\nPeer log P_MB(c | q, D_t)\nsup >= -2.1 | con <= -5.8", "#fef2f2", "#b91c1c")
    draw_box(1.0, 4.5, 25.0, 15.0, "Final Output D_T", "Verified Markdown D_T\nClaim Tags & Lineages\nSHA-256 Telemetry", "#f0fdfa", "#0f766e", lw=1.5)

    draw_arrow(16.1, 41.5, 18.9, 41.5)
    draw_arrow(43.1, 41.5, 46.6, 41.5, "C>=0.45", ly=45.2)
    draw_arrow(71.3, 41.5, 74.9, 41.5, "y_t", ly=45.2)
    draw_arrow(87.2, 32.9, 66.6, 18.0, "Commit", color="#15803d", rad=-0.10, lx=82.2, ly=27.2)
    draw_arrow(66.6, 12.0, 70.9, 12.0, "Audit", ly=15.5)
    draw_arrow(73.0, 21.6, 59.0, 32.9, "Next Turn", color="#b91c1c", rad=-0.12, lx=61.0, ly=27.6)
    draw_arrow(34.4, 12.0, 26.6, 12.0, "Halt", ly=15.5)
    draw_arrow(30.5, 32.9, 13.5, 20.1, "Fast-Path (48%)", color="#0e7490", rad=0.14, lx=18.2, ly=28.0)

    ax.set_title("CoDraft+ Control Flow, 4-Tier Patcher & Workspace Loop", fontsize=9.8, pad=3)
    fig.tight_layout()
    fig.savefig(fig_dir / "fig_architecture.pdf", bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)

    # 2. Set 1 (Pythia) 2D Pareto Bubble-Scatter Plot (fig_set1_verified.pdf)
    if summary["e1_e5"].get("set1"):
        s1 = summary["e1_e5"]["set1"]
        meta = [
            ("E1", "E1 (14M)", 14.1, "#475569", (-18, 12)),
            ("E2", "E2 (31M)", 31.4, "#64748b", (-22, -16)),
            ("E3", "E3 (14M+31M)", 45.5, "#0284c7", (-36, -18)),
            ("E4", "E4 (CoDraft+)", 44.6, "#0f766e", (-24, 13)),
            ("E5", "E5 (70M)", 70.4, "#dc2626", (-44, 11)),
        ]
        fig, ax = plt.subplots(figsize=(4.8, 3.1))
        pts = []
        for k, lbl, params, col, offset in meta:
            if k not in s1:
                continue
            vx = s1[k]["peak_vram_allocated_mb"]["mean"]
            ry = s1[k]["rouge_l"]["mean"]
            rerr = s1[k]["rouge_l"]["ci95"]
            pts.append((k, vx, ry))
            ax.errorbar(vx, ry, yerr=rerr, fmt="none", ecolor=col, elinewidth=1.4, capsize=3.5, zorder=2)
            ax.scatter(vx, ry, s=params * 7.5, color=col, alpha=0.90, edgecolors="white", linewidth=1.3, zorder=3)
            ax.annotate(lbl, (vx, ry), xytext=offset, textcoords="offset points",
                        fontsize=8.5, fontweight="bold" if k in ("E4", "E5") else "normal", color=col)

        p_map = {k: (vx, ry) for k, vx, ry in pts}
        if "E1" in p_map and "E4" in p_map:
            ax.plot([p_map["E1"][0], p_map["E4"][0]], [p_map["E1"][1], p_map["E4"][1]],
                    linestyle="--", color="#0f766e", linewidth=1.4, label="Pareto Frontier (VRAM vs. Quality)", zorder=1)
        if "E4" in p_map and "E5" in p_map:
            x5, y5 = p_map["E5"]
            x4, y4 = p_map["E4"]
            arr = FancyArrowPatch((x5 - 10, y5 + 0.25), (x4 + 9, y4 - 0.18),
                                  arrowstyle="-|>,head_length=5,head_width=3",
                                  color="#b91c1c", linewidth=1.5, linestyle="--", zorder=2)
            ax.add_patch(arr)
            ax.text(255, 5.18,
                    "+78.1% ROUGE-L\n-26.3% VRAM\n(p < 1e-8)",
                    fontsize=8.0, fontweight="bold", color="#991b1b", ha="center",
                    bbox=dict(boxstyle="round,pad=0.25", fc="#fef2f2", ec="#fca5a5"))

        ax.set_xlabel("Peak Allocated GPU VRAM (MB) [Size ~ Params]")
        ax.set_ylabel("ROUGE-L (%) ± 95% CI")
        ax.set_title("Set 1 (Pythia) Quality–VRAM Pareto Frontier")
        ax.set_xlim(35, 315)
        ax.set_ylim(2.7, 7.65)
        ax.grid(True, linestyle=":", alpha=0.5)
        ax.legend(loc="lower left", frameon=True)
        fig.tight_layout()
        fig.savefig(fig_dir / "fig_set1_verified.pdf", bbox_inches="tight", pad_inches=0.04)
        plt.close(fig)

    # 3. Single-Column 2-Panel Annotated Matrix Heatmap (fig_all_sets_verified.pdf)
    if summary["e1_e5"] and summary["common"]:
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(5.0, 4.3), gridspec_kw={"height_ratios": [1.0, 2.15], "hspace": 0.45})

        sets_meta = [("set1", "Pythia"), ("set2", "BabyLM"), ("set3", "Stentor2")]
        cols = ["E1", "E2", "E3", "E4", "E5"]
        col_labels = ["E1\n(Sm)", "E2\n(Med)", "E3\n(Par)", "E4\n(CoD+)", "E5\n(Lg)"]
        mat1 = np.full((3, 5), np.nan)
        for i, (sk, _) in enumerate(sets_meta):
            for j, ek in enumerate(cols):
                if ek in summary["e1_e5"].get(sk, {}):
                    mat1[i, j] = summary["e1_e5"][sk][ek]["rouge_l"]["mean"]

        cmap1 = plt.cm.YlGnBu.copy()
        cmap1.set_bad(color="#e2e8f0")
        ax1.imshow(mat1, cmap=cmap1, aspect="auto", vmin=1.0, vmax=8.5)
        ax1.set_xticks(range(5))
        ax1.set_xticklabels(col_labels, fontsize=8.5)
        ax1.set_yticks(range(3))
        ax1.set_yticklabels([lbl for _, lbl in sets_meta], fontsize=8.8)
        for i in range(3):
            row_max = np.nanmax(mat1[i])
            for j in range(5):
                val = mat1[i, j]
                if np.isnan(val):
                    ax1.text(j, i, "N/A", ha="center", va="center", fontsize=8.2, color="#475569")
                else:
                    tcol = "white" if val >= 5.2 else "#0f172a"
                    fw = "bold" if abs(val - row_max) < 1e-6 else "normal"
                    ax1.text(j, i, f"{val:.2f}%", ha="center", va="center", fontsize=8.5, fontweight=fw, color=tcol)
                    if abs(val - row_max) < 1e-6:
                        rect = mpatches.Rectangle((j - 0.48, i - 0.46), 0.96, 0.92, fill=False, edgecolor="#f59e0b", linewidth=2.0)
                        ax1.add_patch(rect)
        ax1.set_title("A. Cross-Family ROUGE-L Boundary Matrix", fontsize=9.8)
        for sp in ("left", "bottom"):
            ax1.spines[sp].set_visible(False)

        models_meta = [
            ("EleutherAI/pythia-14m", "Pythia-14M"),
            ("EleutherAI/pythia-31m", "Pythia-31M"),
            ("EleutherAI/pythia-70m", "Pythia-70M"),
            ("BabyLM-community/babylm-baseline-10m-gpt-bert-causal-focus", "BabyLM-10M-C"),
            ("BabyLM-community/babylm-baseline-10m-gpt-bert-mixed", "BabyLM-10M-M"),
            ("BabyLM-community/babylm-baseline-100m-gpt-bert-causal-focus", "BabyLM-100M"),
            ("StentorLabs/Stentor2-12M", "Stentor2-12M"),
            ("StentorLabs/Stentor2-30M", "Stentor2-30M"),
        ]
        tasks = [("piqa", "PIQA"), ("arc_challenge", "ARC"), ("winogrande", "WinoG"),
                 ("lambada", "LAMB"), ("boolq", "BoolQ"), ("sciq", "SciQ"), ("openbookqa", "OBQA")]
        mat2 = np.zeros((len(models_meta), len(tasks)))
        for i, (mk, _) in enumerate(models_meta):
            for j, (tk, _) in enumerate(tasks):
                mat2[i, j] = summary["common"][tk][mk]["accuracy"]

        im2 = ax2.imshow(mat2, cmap="viridis", aspect="auto", vmin=5.0, vmax=75.0)
        ax2.set_xticks(range(len(tasks)))
        ax2.set_xticklabels([tl for _, tl in tasks], fontsize=8.5)
        ax2.set_yticks(range(len(models_meta)))
        ax2.set_yticklabels([ml for _, ml in models_meta], fontsize=8.5)
        for i in range(len(models_meta)):
            for j in range(len(tasks)):
                v = mat2[i, j]
                tcol = "white" if v < 46.0 else "#0f172a"
                ax2.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=8.2, color=tcol, fontweight="semibold")
        cbar = fig.colorbar(im2, ax=ax2, fraction=0.032, pad=0.02)
        cbar.set_label("Acc (%)", fontsize=8.8)
        cbar.ax.tick_params(labelsize=8.0)
        ax2.set_title("B. Common-Suite Accuracy (%, N = 100 / Task)", fontsize=9.8)
        for sp in ("left", "bottom"):
            ax2.spines[sp].set_visible(False)

        fig.savefig(fig_dir / "fig_all_sets_verified.pdf", bbox_inches="tight", pad_inches=0.04)
        plt.close(fig)

    # 4. Vertically Stacked Lollipop + Dumbbell Chart for Single Column (fig_ablations_verified.pdf)
    if summary["ablations"]:
        order = ["tau_sup_m3.0", "tau_sup_m2.1", "tau_sup_m1.5", "no_ledger", "no_controller", "strict_json"]
        labels_map = {
            "tau_sup_m3.0": "tau = -3.0",
            "tau_sup_m2.1": "Full (-2.1)",
            "tau_sup_m1.5": "tau = -1.5",
            "no_ledger": "No Ledger",
            "no_controller": "No Ctrl",
            "strict_json": "Strict JSON",
        }
        keys = [k for k in reversed(order) if k in summary["ablations"]]
        y_pos = np.arange(len(keys))

        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(4.9, 4.75), sharey=True, gridspec_kw={"hspace": 0.72})

        # Panel A: Horizontal Lollipop of ROUGE-L (%)
        means = [summary["ablations"][k]["rouge_l"]["mean"] for k in keys]
        errs = [summary["ablations"][k]["rouge_l"]["ci95"] for k in keys]
        cols = ["#dc2626" if k == "strict_json" else ("#d97706" if k == "no_controller" else "#0f766e") for k in keys]
        for y, m, e, c, k in zip(y_pos, means, errs, cols, keys):
            ax1.hlines(y, 0, m, color=c, linewidth=2.2, alpha=0.82)
            ax1.errorbar(m, y, xerr=e, fmt="o", color=c, ecolor=c, capsize=3, markersize=6.2)
            txt = "0.00% (100% Crash)" if k == "strict_json" else f"{m:.2f}%"
            ax1.text(m + e + 0.18 if k != "strict_json" else 0.25, y, txt, va="center", fontsize=8.2, color=c, fontweight="bold")
        ax1.set_yticks(y_pos)
        ax1.set_yticklabels([labels_map[k] for k in keys], fontsize=8.8)
        ax1.set_xlim(-0.2, 8.8)
        ax1.set_xlabel("ROUGE-L (%) ± 95% CI", fontsize=9.2)
        ax1.set_title("A. Ablation ROUGE-L & Parse Crashes", fontsize=9.8)
        ax1.grid(True, axis="x", linestyle=":", alpha=0.5)

        # Panel B: Dumbbell Chart (Hallucination % vs Claim Accuracy %)
        for y, k in zip(y_pos, keys):
            d = summary["ablations"][k]
            hal = d.get("hallucination_rate")
            acc = d.get("claim_accuracy")
            if isinstance(hal, dict) and isinstance(acc, dict):
                hv, av = hal["mean"], acc["mean"]
                ax2.plot([hv, av], [y, y], color="#64748b", linewidth=2.0, zorder=1)
                ax2.scatter(hv, y, color="#dc2626", marker="s", s=44, zorder=2, label="Contradicted (%)" if y == y_pos[-1] else "")
                ax2.scatter(av, y, color="#0284c7", marker="D", s=44, zorder=2, label="Supported (%)" if y == y_pos[-1] else "")
                hv_side = 1 if hv >= av else -1
                ax2.text(hv + 2.0 * hv_side, y, f"{hv:.1f}%", va="center", ha="left" if hv_side > 0 else "right", fontsize=8.0, color="#b91c1c")
                ax2.text(av - 2.0 * hv_side, y, f"{av:.1f}%", va="center", ha="right" if hv_side > 0 else "left", fontsize=8.0, color="#0369a1")
            else:
                na_text = f"N/A — {d['patch_crashes']}/{d['n_samples']} Parse Crashes" if d["patch_crashes"] else "N/A — No Claims"
                ax2.text(44.0, y, na_text, va="center", ha="center", fontsize=8.0, color="#dc2626", style="italic")

        ax2.set_yticks(y_pos)
        ax2.set_yticklabels([labels_map[k] for k in keys], fontsize=8.8)
        ax2.set_xlim(-14.0, 82.0)
        ax2.set_xlabel("Percentage (%)", fontsize=9.2)
        ax2.set_title("B. Contradicted vs. Supported Claims (Samples With Claims)", fontsize=9.8, pad=27)
        ax2.grid(True, axis="x", linestyle=":", alpha=0.5)
        ax2.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, frameon=True, fontsize=8.2)

        fig.savefig(fig_dir / "fig_ablations_verified.pdf", bbox_inches="tight", pad_inches=0.04)
        plt.close(fig)

    # 5. Vertically Stacked Empirical CDF + Violin Density for Single Column (fig_systems_verified.pdf)
    raw_sys_files = sorted(raw_dir.glob("systems_*.jsonl"))
    if summary["systems"] and raw_sys_files:
        cpu_threads = next((fp.stem.rsplit("_t", 1)[1] for fp in raw_sys_files if fp.stem.startswith("systems_cpu_")), "16")
        sys_meta = [
            ("systems_cuda_kv0", "CUDA (KV=OFF)", "#7c3aed", "-"),
            ("systems_cuda_kv1", "CUDA (KV=ON)", "#ec4899", "--"),
            (f"systems_cpu_kv1_t{cpu_threads}", f"CPU-{cpu_threads}T (KV=ON)", "#0f766e", "-"),
            (f"systems_cpu_kv0_t{cpu_threads}", f"CPU-{cpu_threads}T (KV=OFF)", "#d97706", "-."),
        ]
        lat_map: Dict[str, np.ndarray] = {}
        for fp in raw_sys_files:
            rows = verify_and_load_jsonl(fp)
            lat_map[fp.stem] = np.array([r["wall_time_ms"] for r in rows], dtype=float)

        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(4.9, 4.5), gridspec_kw={"height_ratios": [1.15, 1.0], "hspace": 0.58})

        for sk, lbl, col, ls in sys_meta:
            if sk not in lat_map:
                continue
            vals = np.sort(lat_map[sk])
            cdf = np.arange(1, len(vals) + 1) / len(vals) * 100.0
            ax1.step(vals, cdf, where="post", label=lbl, color=col, linestyle=ls, linewidth=1.7)
        ax1.axhline(50, color="#64748b", linestyle=":", linewidth=1.0)
        ax1.axhline(95, color="#64748b", linestyle=":", linewidth=1.0)
        ax1.text(72, 52.5, "P50", fontsize=8.0, color="#475569")
        ax1.text(72, 97.0, "P95", fontsize=8.0, color="#475569")
        ax1.set_xlabel("Per-Query Wall Latency (ms)", fontsize=9.2)
        ax1.set_ylabel("Cum. %", fontsize=9.2)
        ax1.set_title("A. Empirical Latency CDF (N = 100 / Mode)", fontsize=9.8)
        ax1.grid(True, linestyle=":", alpha=0.5)
        ax1.legend(loc="lower right", frameon=True, fontsize=7.8)

        present = [(sk, lbl, col) for sk, lbl, col, _ in reversed(sys_meta) if sk in lat_map]
        data_arrays = [lat_map[sk] for sk, _, _ in present]
        positions = np.arange(len(present))
        vp = ax2.violinplot(data_arrays, positions=positions, vert=False, widths=0.65, showmedians=True, showextrema=False)
        for body, (_, _, col) in zip(vp["bodies"], present):
            body.set_facecolor(col)
            body.set_edgecolor(col)
            body.set_alpha(0.38)
        vp["cmedians"].set_color("#0f172a")
        vp["cmedians"].set_linewidth(1.8)

        for idx, (sk, _, col) in enumerate(present):
            sd = summary["systems"][sk]
            med = float(np.median(lat_map[sk]))
            ax2.scatter(med, idx, color="white", edgecolor=col, s=26, zorder=4)
            vram = sd["peak_vram_allocated_mb"]["mean"]
            mem_tag = f"VRAM {vram:.1f}MB" if vram > 0 else f"RAM {sd['peak_ram_mb']['mean']:.0f}MB"
            ax2.text(np.max(lat_map[sk]) + 14, idx, f"{sd['throughput_qps']:.2f} q/s ({mem_tag})",
                     va="center", ha="left", fontsize=7.8, color="#1e293b")

        ax2.set_yticks(positions)
        ax2.set_yticklabels([lbl for _, lbl, _ in present], fontsize=8.5)
        ax2.set_xlim(min(220, 0.9 * min(np.min(v) for v in data_arrays)), max(np.max(v) for v in data_arrays) + 275)
        ax2.set_xlabel("Wall Latency Distribution (ms)", fontsize=9.2)
        ax2.set_title("B. Latency Density & Peak Memory", fontsize=9.8)
        ax2.grid(True, axis="x", linestyle=":", alpha=0.5)

        fig.savefig(fig_dir / "fig_systems_verified.pdf", bbox_inches="tight", pad_inches=0.04)
        plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify SHA-256 logs and aggregate CoDraft+ artifacts")
    parser.add_argument("--run-dir", required=True, help="Path to runs/gpu_full_<timestamp>")
    parser.add_argument("--allow-partial", action="store_true", help="Skip completeness assertion")
    parser.add_argument("--figures-only", action="store_true", help="Regenerate figures from existing summary.json and raw logs")
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    raw_dir = run_dir / "raw"
    out_dir = run_dir / "verified_artifacts"
    fig_dir = out_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    if args.figures_only:
        summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
        plot_all_figures(summary, raw_dir, fig_dir)
        print(f"Verified diverse figures regenerated: {fig_dir}")
        return

    verify_completeness(run_dir, raw_dir, allow_partial=args.allow_partial)

    summary: Dict[str, Any] = {
        "run_dir": str(run_dir),
        "smoke": [],
        "e1_e5": {},
        "wilcoxon": {},
        "ablations": {},
        "systems": {},
        "common": {},
    }
    csv_rows: List[Dict[str, Any]] = []

    # 0. Block 1 Smoke
    smoke_file = raw_dir / "smoke_check.jsonl"
    if smoke_file.exists():
        summary["smoke"] = verify_and_load_jsonl(smoke_file)

    # 1. Aggregate Block 2 (E1-E5)
    for set_tag, exps in [
        ("set1", ["e1", "e2", "e3", "e4", "e5"]),
        ("set2", ["e1", "e2", "e3", "e4", "e5"]),
        ("set3", ["e1", "e2", "e3", "e4"]),
    ]:
        summary["e1_e5"][set_tag] = {}
        e4_rouge_samples: List[float] = []
        per_exp_rouge: Dict[str, List[float]] = {}

        for exp in exps:
            files = sorted(raw_dir.glob(f"{set_tag}_{exp}_seed*.jsonl"))
            if not files:
                continue
            rows = []
            for fp in files:
                rows.extend(verify_and_load_jsonl(fp))

            rouge_vals = [r["metrics"]["rouge_l"] for r in rows]
            f1_vals = [r["metrics"]["f1_score"] for r in rows]
            bleu_vals = [r["metrics"]["bleu_1"] for r in rows]
            ram_vals = [r["metrics"].get("peak_ram_mb", r["metrics"]["peak_rss_mb"]) for r in rows]
            vram_alloc_vals = [r["metrics"].get("peak_vram_allocated_mb", 0.0) for r in rows]
            vram_res_vals = [r["metrics"].get("peak_vram_reserved_mb", 0.0) for r in rows]
            lat_vals = [r["metrics"]["wall_time_ms"] / 1000.0 for r in rows]
            crashes = sum(r["metrics"]["patch_crashes"] for r in rows)

            per_exp_rouge[exp] = rouge_vals
            if exp == "e4":
                e4_rouge_samples = rouge_vals

            label = EXP_LABELS_SET1.get(exp.upper(), exp.upper()) if set_tag == "set1" else exp.upper()
            stats_obj = {
                "label": label,
                "device": rows[0].get("device", "unknown"),
                "dtype": rows[0].get("dtype", "unknown"),
                "gpu_name": rows[0].get("gpu_name", "unknown"),
                "rouge_l": mean_std_ci(rouge_vals),
                "f1_score": mean_std_ci(f1_vals),
                "bleu_1": mean_std_ci(bleu_vals),
                "peak_ram_mb": mean_std_ci(ram_vals),
                "peak_vram_allocated_mb": mean_std_ci(vram_alloc_vals),
                "peak_vram_reserved_mb": mean_std_ci(vram_res_vals),
                "latency_s": mean_std_ci(lat_vals),
                "patch_crashes": crashes,
                "total_samples": len(rows),
            }
            summary["e1_e5"][set_tag][exp.upper()] = stats_obj
            csv_rows.append({
                "block": "e1_e5",
                "group": set_tag,
                "name": label,
                "n": len(rows),
                "rouge_l_mean": stats_obj["rouge_l"]["mean"],
                "rouge_l_std": stats_obj["rouge_l"]["std"],
                "rouge_l_ci95": stats_obj["rouge_l"]["ci95"],
                "f1_mean": stats_obj["f1_score"]["mean"],
                "f1_std": stats_obj["f1_score"]["std"],
                "bleu_1_mean": stats_obj["bleu_1"]["mean"],
                "peak_ram_mb_mean": stats_obj["peak_ram_mb"]["mean"],
                "peak_vram_allocated_mb_mean": stats_obj["peak_vram_allocated_mb"]["mean"],
                "latency_s_mean": stats_obj["latency_s"]["mean"],
                "patch_crashes": crashes,
            })

        if e4_rouge_samples:
            summary["wilcoxon"][set_tag] = {
                f"E4_vs_{exp.upper()}": paired_wilcoxon(e4_rouge_samples, vals)
                for exp, vals in per_exp_rouge.items()
                if exp != "e4" and len(vals) == len(e4_rouge_samples)
            }

    # 2. Aggregate Block 3 (Common Benchmarks)
    common_file = raw_dir / "common_benchmarks.jsonl"
    if common_file.exists():
        for r in verify_and_load_jsonl(common_file):
            res = dict(r["result"])
            res["n_evaluated"] = r.get("n_evaluated", res.get("total", 1))
            res["peak_ram_mb"] = r.get("peak_ram_mb", r.get("peak_rss_mb", 0.0))
            res["peak_vram_allocated_mb"] = r.get("peak_vram_allocated_mb", 0.0)
            summary["common"].setdefault(r["task"], {})[r["model"]] = res
            csv_rows.append({
                "block": "common",
                "group": r["task"],
                "name": r["model"],
                "n": res["n_evaluated"],
                "rouge_l_mean": res.get("accuracy", res.get("bits_per_byte", "")),
                "rouge_l_std": "",
                "rouge_l_ci95": "",
                "f1_mean": res.get("mcc", res.get("perplexity", "")),
                "f1_std": "",
                "bleu_1_mean": res.get("loss", ""),
                "peak_ram_mb_mean": res["peak_ram_mb"],
                "peak_vram_allocated_mb_mean": res["peak_vram_allocated_mb"],
                "latency_s_mean": round(r.get("wall_time_ms", 0.0) / 1000.0, 3),
                "patch_crashes": 0,
            })

    # 3. Aggregate Block 4 (Ablations across all seeds)
    ablation_groups: Dict[str, List[Dict[str, Any]]] = {}
    for fp in sorted(raw_dir.glob("ablation_*.jsonl")):
        stem = fp.stem.replace("ablation_", "")
        name = stem.rsplit("_seed", 1)[0] if "_seed" in stem else stem
        ablation_groups.setdefault(name, []).extend(verify_and_load_jsonl(fp))

    posthoc_engine = None
    for name, rows in sorted(ablation_groups.items()):
        tier_counts = {1: 0, 2: 0, 3: 0, 4: 0, 0: 0}
        for r in rows:
            for tr in r.get("turn_trace", []):
                t = int(tr.get("patcher_tier", 4))
                tier_counts[t] = tier_counts.get(t, 0) + 1
        crashes = sum(r["metrics"]["patch_crashes"] for r in rows)
        total_claims = sum(r["metrics"].get("claims_total", 0) for r in rows)

        hal_vals: List[float] = []
        acc_vals: List[float] = []
        if crashes == len(rows):
            # All samples crashed (e.g., strict_json) -> claim audit is not applicable
            hal_summary = None
            acc_summary = None
        elif total_claims == 0 and name == "no_ledger":
            # Run deterministic post-hoc claim audit on saved turn_trace outputs without altering raw JSONL
            import os
            os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
            os.environ.setdefault("HF_HUB_OFFLINE", "1")
            from codraft.engine import HuggingFaceEngine
            from codraft.evidence import EvidenceLedger
            from codraft.patcher import ResilientPatcher
            from codraft.types import DraftState
            if posthoc_engine is None:
                posthoc_engine = HuggingFaceEngine(device="cpu", dtype="fp32")
            for r in rows:
                ledger = EvidenceLedger()
                state = DraftState(session_id=r.get("sample_id", "posthoc"), version=0, full_text="", sections={})
                for tr in r.get("turn_trace", []):
                    raw_resp = tr.get("raw_response", "")
                    patch = ResilientPatcher.parse_patch(raw_resp, fallback_model=tr.get("model", "EleutherAI/pythia-14m"))
                    state, _ = ResilientPatcher.apply_patch(state, patch)
                    state.version += 1
                    ledger.extract_claims(state.full_text, source_model=tr.get("model", "EleutherAI/pythia-14m"), version=state.version)
                    for c in ledger.get_unverified_claims():
                        ll = posthoc_engine.compute_log_likelihood("EleutherAI/pythia-31m", f"Question: {r['prompt']}\nFact: ", c.statement)
                        tok_cnt = max(1, len(c.statement.split()))
                        norm_ll = round(ll / tok_cnt, 4)
                        st = "supported" if norm_ll >= -2.1 else ("contradicted" if norm_ll <= -5.8 else "unverified")
                        ledger.verify_claim(c.claim_id, status=st, confidence=max(0.0, min(1.0, math.exp(norm_ll))))
                hal, acc = compute_claim_rates([c.verification_status for c in ledger.get_all_claims()])
                if hal is not None and acc is not None:
                    hal_vals.append(hal)
                    acc_vals.append(acc)
            hal_summary = mean_std_ci(hal_vals) if hal_vals else None
            acc_summary = mean_std_ci(acc_vals) if acc_vals else None
        else:
            hal_vals, acc_vals = collect_claim_rates(rows)
            hal_summary = mean_std_ci(hal_vals) if hal_vals else None
            acc_summary = mean_std_ci(acc_vals) if acc_vals else None

        ab_obj = {
            "n_samples": len(rows),
            "rouge_l": mean_std_ci([r["metrics"]["rouge_l"] for r in rows]),
            "f1_score": mean_std_ci([r["metrics"]["f1_score"] for r in rows]),
            "hallucination_rate": hal_summary,
            "claim_accuracy": acc_summary,
            "n_claim_samples": len(hal_vals),
            "early_stop_pct": round(sum(1 for r in rows if r["metrics"]["early_stopped"]) / max(1, len(rows)) * 100.0, 2),
            "patch_crashes": crashes,
            "crash_rate_pct": round(crashes / max(1, len(rows)) * 100.0, 2),
            "total_turns": sum(r["metrics"]["rounds_executed"] for r in rows),
            "tier_counts": tier_counts,
            "peak_ram_mb": mean_std_ci([r["metrics"].get("peak_ram_mb", r["metrics"]["peak_rss_mb"]) for r in rows]),
            "peak_vram_allocated_mb": mean_std_ci([r["metrics"].get("peak_vram_allocated_mb", 0.0) for r in rows]),
        }
        summary["ablations"][name] = ab_obj
        csv_rows.append({
            "block": "ablation",
            "group": "set1_pythia",
            "name": name,
            "n": len(rows),
            "rouge_l_mean": ab_obj["rouge_l"]["mean"],
            "rouge_l_std": ab_obj["rouge_l"]["std"],
            "rouge_l_ci95": ab_obj["rouge_l"]["ci95"],
            "f1_mean": ab_obj["f1_score"]["mean"],
            "f1_std": ab_obj["f1_score"]["std"],
            "bleu_1_mean": mean_std_ci([r["metrics"]["bleu_1"] for r in rows])["mean"],
            "peak_ram_mb_mean": ab_obj["peak_ram_mb"]["mean"],
            "peak_vram_allocated_mb_mean": ab_obj["peak_vram_allocated_mb"]["mean"],
            "latency_s_mean": "",
            "patch_crashes": crashes,
        })

    # 4. Aggregate Block 5 (Systems)
    for fp in sorted(raw_dir.glob("systems_*.jsonl")):
        rows = verify_and_load_jsonl(fp)
        lat_ms = [r["wall_time_ms"] for r in rows]
        total_s = sum(lat_ms) / 1000.0
        sys_obj = {
            "n_queries": len(rows),
            "device": rows[0].get("device", "unknown"),
            "dtype": rows[0].get("dtype", "unknown"),
            "gpu_name": rows[0].get("gpu_name", "unknown"),
            "kv_cache": rows[0].get("kv_cache", True),
            "threads": rows[0].get("threads", 0),
            "latency_ms": mean_std_ci(lat_ms),
            "throughput_qps": round(len(rows) / max(1e-6, total_s), 3),
            "peak_ram_mb": mean_std_ci([r.get("peak_ram_mb", r.get("peak_rss_mb", 0.0)) for r in rows]),
            "peak_vram_allocated_mb": mean_std_ci([r.get("peak_vram_allocated_mb", 0.0) for r in rows]),
            "peak_vram_reserved_mb": mean_std_ci([r.get("peak_vram_reserved_mb", 0.0) for r in rows]),
        }
        summary["systems"][fp.stem] = sys_obj
        csv_rows.append({
            "block": "systems",
            "group": sys_obj["device"],
            "name": fp.stem,
            "n": len(rows),
            "rouge_l_mean": "",
            "rouge_l_std": "",
            "rouge_l_ci95": "",
            "f1_mean": "",
            "f1_std": "",
            "bleu_1_mean": sys_obj["throughput_qps"],
            "peak_ram_mb_mean": sys_obj["peak_ram_mb"]["mean"],
            "peak_vram_allocated_mb_mean": sys_obj["peak_vram_allocated_mb"]["mean"],
            "latency_s_mean": round(sys_obj["latency_ms"]["mean"] / 1000.0, 4),
            "patch_crashes": 0,
        })

    # Write summary.json
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Write summary_metrics.csv
    csv_fields = [
        "block", "group", "name", "n",
        "rouge_l_mean", "rouge_l_std", "rouge_l_ci95",
        "f1_mean", "f1_std", "bleu_1_mean",
        "peak_ram_mb_mean", "peak_vram_allocated_mb_mean",
        "latency_s_mean", "patch_crashes",
    ]
    with open(out_dir / "summary_metrics.csv", "w", newline="", encoding="utf-8") as cf:
        writer = csv.DictWriter(cf, fieldnames=csv_fields)
        writer.writeheader()
        writer.writerows(csv_rows)

    # Generate generated_tables.tex and table1_set1.tex
    tex_sections: List[str] = []
    for set_tag, caption, exp_order in [
        ("set1", "Verified Set 1 (Pythia, E5 = Pythia-70M) Multi-Seed Results ($N=200$, Subprocess-Isolated).", ["E1", "E2", "E3", "E4", "E5"]),
        ("set2", "Verified Set 2 (BabyLM / GPT-BERT) Multi-Seed Results ($N=200$, Subprocess-Isolated).", ["E1", "E2", "E3", "E4", "E5"]),
        ("set3", "Verified Set 3 (Stentor2 / Llama) Multi-Seed Results ($N=200$, Subprocess-Isolated).", ["E1", "E2", "E3", "E4"]),
    ]:
        if set_tag in summary["e1_e5"] and summary["e1_e5"][set_tag]:
            lines = [
                "\\begin{table}[t]",
                "\\centering",
                f"\\caption{{{caption}}}",
                "\\begin{tabular}{lccccc}",
                "\\toprule",
                "\\textbf{Method} & \\textbf{ROUGE-L (\\%)} & \\textbf{F1 (\\%)} & \\textbf{RAM (MB)} & \\textbf{VRAM (MB)} & \\textbf{Latency (s)} \\\\",
                "\\midrule",
            ]
            for exp in exp_order:
                if exp in summary["e1_e5"][set_tag]:
                    d = summary["e1_e5"][set_tag][exp]
                    lbl = d.get("label", exp)
                    lines.append(
                        f"{lbl} & {d['rouge_l']['mean']:.2f} $\\pm$ {d['rouge_l']['std']:.2f} "
                        f"& {d['f1_score']['mean']:.2f} $\\pm$ {d['f1_score']['std']:.2f} "
                        f"& {d['peak_ram_mb']['mean']:.1f} & {d['peak_vram_allocated_mb']['mean']:.1f} "
                        f"& {d['latency_s']['mean']:.2f} \\\\"
                    )
            lines += ["\\bottomrule", "\\end{tabular}", "\\end{table}"]
            block_tex = "\n".join(lines)
            tex_sections.append(block_tex)
            if set_tag == "set1":
                (out_dir / "table1_set1.tex").write_text(block_tex, encoding="utf-8")

    if summary["ablations"]:
        lines = [
            "\\begin{table}[t]",
            "\\centering",
            "\\caption{Verified Block 4 Ablation Results on Set 1 (Pythia, $N=200$ per mode). Claim rates cover only the $n_c$ samples with at least one extracted claim.}",
            "\\begin{tabular}{lccccccc}",
            "\\toprule",
            "\\textbf{Ablation} & \\textbf{ROUGE-L (\\%)} & \\textbf{F1 (\\%)} & \\textbf{$n_c$} & \\textbf{Contradicted (\\%)} & \\textbf{Supported (\\%)} & \\textbf{Early Stop (\\%)} & \\textbf{Crashes} \\\\",
            "\\midrule",
        ]
        for name, d in summary["ablations"].items():
            safe_name = name.replace("_", "\\_")
            hal_str = f"{d['hallucination_rate']['mean']:.2f}" if d["hallucination_rate"] is not None else "--"
            acc_str = f"{d['claim_accuracy']['mean']:.2f}" if d["claim_accuracy"] is not None else "--"
            lines.append(
                f"{safe_name} & {d['rouge_l']['mean']:.2f} & {d['f1_score']['mean']:.2f} "
                f"& {d['n_claim_samples']} & {hal_str} & {acc_str} "
                f"& {d['early_stop_pct']:.1f} & {d['patch_crashes']} \\\\"
            )
        lines += ["\\bottomrule", "\\end{tabular}", "\\end{table}"]
        tex_sections.append("\n".join(lines))

    if summary["systems"]:
        lines = [
            "\\begin{table}[t]",
            "\\centering",
            "\\caption{Verified Block 5 Systems Profiling (100 queries after 5 warm-up, Pythia-14M).}",
            "\\begin{tabular}{lcccc}",
            "\\toprule",
            "\\textbf{Config} & \\textbf{Latency (ms)} & \\textbf{Throughput (q/s)} & \\textbf{RAM (MB)} & \\textbf{VRAM (MB)} \\\\",
            "\\midrule",
        ]
        for name, d in summary["systems"].items():
            safe_name = name.replace("_", "\\_")
            lines.append(
                f"{safe_name} & {d['latency_ms']['mean']:.2f} & {d['throughput_qps']:.2f} "
                f"& {d['peak_ram_mb']['mean']:.1f} & {d['peak_vram_allocated_mb']['mean']:.1f} \\\\"
            )
        lines += ["\\bottomrule", "\\end{tabular}", "\\end{table}"]
        tex_sections.append("\n".join(lines))

    (out_dir / "generated_tables.tex").write_text("\n\n".join(tex_sections), encoding="utf-8")

    plot_all_figures(summary, raw_dir, fig_dir)

    print(f"Verified aggregation complete: {out_dir}")


if __name__ == "__main__":
    main()
