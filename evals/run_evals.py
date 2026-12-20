"""Automated 30-query evaluation harness comparing BM25 vs. Vector vs. Hybrid RRF."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.corpus import DEFAULT_CLAUSES  # noqa: E402
from app.retrieval import HybridRetriever  # noqa: E402
from app.verifier import run_triage  # noqa: E402


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, int(round((len(s) - 1) * pct)))
    return s[idx]


def main() -> None:
    dataset = json.loads((ROOT_DIR / "evals" / "dataset.json").read_text(encoding="utf-8"))
    retriever = HybridRetriever(DEFAULT_CLAUSES)
    answerable = [d for d in dataset if not d["expect_abstain"]]
    ungrounded = [d for d in dataset if d["expect_abstain"]]

    mode_metrics = {}
    for mode in ("bm25", "vector", "hybrid"):
        recall_hits = 0
        mrr_sum = 0.0
        latencies = []
        for item in answerable:
            t0 = time.perf_counter()
            hits = retriever.search(item["query"], top_k=5, mode=mode)
            latencies.append((time.perf_counter() - t0) * 1000.0)
            hit_ids = [h.clause.clause_id for h in hits]
            expected = set(item["expected_clauses"])
            if expected & set(hit_ids):
                recall_hits += 1
            for rank, cid in enumerate(hit_ids, start=1):
                if cid in expected:
                    mrr_sum += 1.0 / rank
                    break
        mode_metrics[mode] = {
            "recall_at_5": round(recall_hits / len(answerable), 4),
            "mrr": round(mrr_sum / len(answerable), 4),
            "p50_ms": round(percentile(latencies, 0.50), 2),
            "p95_ms": round(percentile(latencies, 0.95), 2),
        }

    # Full end-to-end verification metrics on Hybrid mode
    tp = fp = fn = 0
    abstain_correct = 0
    false_abstains = 0
    e2e_latencies = []

    for item in dataset:
        res = run_triage(item["query"], retriever, audit=None, mode="hybrid", create_approvals=False)
        e2e_latencies.append(res["latency_ms"])
        if item["expect_abstain"]:
            if res["abstained"]:
                abstain_correct += 1
            continue
        if res["abstained"]:
            false_abstains += 1
        pred_conflict = len(res["contradictions"]) > 0
        if item["expect_contradiction"] and pred_conflict:
            tp += 1
        elif not item["expect_contradiction"] and pred_conflict:
            fp += 1
        elif item["expect_contradiction"] and not pred_conflict:
            fn += 1

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    refusal_acc = abstain_correct / len(ungrounded) if ungrounded else 0.0
    false_abstain_rate = false_abstains / len(answerable) if answerable else 0.0

    results = {
        "dataset_size": len(dataset),
        "answerable_queries": len(answerable),
        "ungrounded_queries": len(ungrounded),
        "retrieval": mode_metrics,
        "contradiction_detection": {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
        },
        "grounding_safety": {
            "refusal_accuracy": round(refusal_acc, 4),
            "false_abstention_rate": round(false_abstain_rate, 4),
        },
        "e2e_latency_ms": {
            "p50": round(percentile(e2e_latencies, 0.50), 2),
            "p95": round(percentile(e2e_latencies, 0.95), 2),
            "p99": round(percentile(e2e_latencies, 0.99), 2),
        },
    }

    out_path = ROOT_DIR / "evals" / "results.json"
    out_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2))

    # Enforce strict CI quality gates
    hybrid_r5 = mode_metrics["hybrid"]["recall_at_5"]
    if hybrid_r5 < 0.90 or f1 < 0.85 or refusal_acc < 0.90 or false_abstain_rate > 0.10:
        print("EVAL_GATE_FAILED", file=sys.stderr)
        raise SystemExit(1)
    print("EVAL_GATE_PASSED")


if __name__ == "__main__":
    main()
