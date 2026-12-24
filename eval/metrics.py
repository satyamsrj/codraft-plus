import math
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

def compute_bits_per_byte(loss_nats: float, num_tokens: int, num_bytes: int) -> float:
    """
    Computes bits-per-byte (BPB) for tokenizer-independent language modeling evaluation:
    BPB = (loss_nats / ln(2)) * (num_tokens / num_bytes)
    """
    if num_bytes <= 0 or num_tokens <= 0:
        return 0.0
    bits_per_token = loss_nats / math.log(2.0)
    return round(bits_per_token * (num_tokens / num_bytes), 4)

def compute_mcc(tp: int, tn: int, fp: int, fn: int) -> float:
    """
    Computes Matthews Correlation Coefficient (MCC) for binary classification (e.g. CoLA).
    MCC = (TP*TN - FP*FN) / sqrt((TP+FP)*(TP+FN)*(TN+FP)*(TN+FN))
    """
    numerator = float(tp * tn - fp * fn)
    denominator = math.sqrt(float((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn)))
    if denominator == 0.0:
        return 0.0
    return round(numerator / denominator, 4)

def compute_confidence_interval_95(accuracy: float, sample_size: int) -> Tuple[float, float]:
    """
    Computes standard 95% Wald confidence interval for classification accuracy.
    Margin = 1.96 * sqrt(p * (1 - p) / N)
    """
    if sample_size <= 0:
        return (0.0, 0.0)
    p = accuracy / 100.0 if accuracy > 1.0 else accuracy
    margin = 1.96 * math.sqrt(max(0.0, p * (1.0 - p)) / sample_size)
    lower = max(0.0, (p - margin) * 100.0)
    upper = min(100.0, (p + margin) * 100.0)
    return (round(lower, 2), round(upper, 2))

def compute_claim_rates(statuses: List[str]) -> Tuple[Optional[float], Optional[float]]:
    """
    Computes (contradicted %, supported %) over a sample's claims.
    Both rates are undefined (None) when no claims were extracted.
    """
    if not statuses:
        return (None, None)
    contradicted = sum(1 for s in statuses if s == "contradicted")
    supported = sum(1 for s in statuses if s == "supported")
    return (
        round(contradicted / len(statuses) * 100.0, 2),
        round(supported / len(statuses) * 100.0, 2),
    )

def collect_claim_rates(rows: List[Dict[str, Any]]) -> Tuple[List[float], List[float]]:
    """
    Collects per-sample (hallucination, accuracy) rates from logged rows, skipping samples without claims.
    Filters on claims_total because older logs recorded 0% / 100% for those samples.
    """
    scored = [
        r["metrics"] for r in rows
        if r["metrics"].get("claims_total", 0) > 0 and r["metrics"].get("hallucination_rate") is not None
    ]
    return ([m["hallucination_rate"] for m in scored], [m["claim_accuracy"] for m in scored])

def compute_lambada_last_word_match(prediction: str, ground_truth_last_word: str) -> bool:
    """
    Evaluates LAMBADA last-word prediction accuracy.
    """
    pred_words = prediction.strip().split()
    if not pred_words:
        return False
    pred_last = pred_words[-1].strip(".,!?:;\"'()[]{}").lower()
    target_last = ground_truth_last_word.strip(".,!?:;\"'()[]{}").lower()
    return pred_last == target_last

