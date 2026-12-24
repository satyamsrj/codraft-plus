"""Scores content-free answers on the generative queries with the same metrics used for E1-E5."""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from eval.benchmark import compute_token_f1
from eval.benchmark_data import GENERATIVE_BENCHMARK_QUERIES
from eval.run_full_validation import compute_bleu_1, compute_rouge_l

STOPWORDS = "the a is of to and in it by that because an"

BASELINES = {
    "echo_question": lambda q: q["query"],
    "constant_stopwords": lambda q: STOPWORDS,
}


def main() -> None:
    n = len(GENERATIVE_BENCHMARK_QUERIES)
    for name, answer in BASELINES.items():
        scores = [
            (compute_rouge_l(answer(q), q["reference"]), compute_token_f1(answer(q), q["reference"]), compute_bleu_1(answer(q), q["reference"]))
            for q in GENERATIVE_BENCHMARK_QUERIES
        ]
        rouge_l, f1, bleu_1 = (sum(col) / n for col in zip(*scores))
        print(f"{name}: N={n} ROUGE-L={rouge_l:.2f} F1={f1:.2f} BLEU-1={bleu_1:.2f}")


if __name__ == "__main__":
    main()
