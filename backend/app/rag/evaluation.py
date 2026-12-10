"""Small, repeatable top-k retrieval evaluation helpers."""

from collections.abc import Callable
from typing import Any


def evaluate_queries(
    samples: list[dict[str, Any]], top_k: int, retrieve: Callable[[str, int], list[dict[str, Any]]]
) -> dict[str, Any]:
    """Compute hit rate, recall@k, and reciprocal rank from expected source IDs."""
    hit_total = 0
    recall_total = 0.0
    reciprocal_rank_total = 0.0
    details = []
    for sample in samples:
        expected = set(sample["expected_source_ids"])
        results = retrieve(sample["question"], top_k)
        returned = [item["source_id"] for item in results]
        found = expected & set(returned)
        first_rank = next((index + 1 for index, source_id in enumerate(returned) if source_id in expected), None)
        hit_total += bool(found)
        recall_total += len(found) / len(expected) if expected else 0.0
        reciprocal_rank_total += (1 / first_rank) if first_rank else 0.0
        details.append({
            "question": sample["question"],
            "expected_source_ids": sorted(expected),
            "retrieved_source_ids": returned,
            "hit": bool(found),
            "recall_at_k": round(len(found) / len(expected), 4) if expected else 0.0,
        })
    count = len(samples)
    return {
        "sample_count": count,
        "top_k": top_k,
        "hit_rate_at_k": round(hit_total / count, 4) if count else 0.0,
        "mean_recall_at_k": round(recall_total / count, 4) if count else 0.0,
        "mean_reciprocal_rank": round(reciprocal_rank_total / count, 4) if count else 0.0,
        "details": details,
    }
