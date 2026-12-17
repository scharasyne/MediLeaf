"""Independent IR and RAG evaluation metrics for MediLeaf."""

from __future__ import annotations

import math
from typing import Any


def evaluate_retrieval_query(
    retrieved_ids: list[str],
    gold_ids: list[str],
    required_ids: list[str] | None = None,
    k: int = 5,
) -> dict[str, float]:
    """Compute Hit Rate@k, Recall@k, Precision@k, MRR@k, nDCG@k, and complete-evidence@k."""
    top_k = retrieved_ids[:k]
    gold_set = set(gold_ids)
    req_set = set(required_ids) if required_ids is not None else gold_set

    if not gold_set:
        return {}

    hits = [1.0 if cid in gold_set else 0.0 for cid in top_k]
    num_hits = sum(hits)

    hit_rate = 1.0 if num_hits > 0 else 0.0
    recall = num_hits / len(gold_set)
    precision = num_hits / k if k > 0 else 0.0

    mrr = 0.0
    for rank, h in enumerate(hits, start=1):
        if h > 0:
            mrr = 1.0 / rank
            break

    dcg = sum(h / math.log2(rank + 1) for rank, h in enumerate(hits, start=1))
    ideal_hits = min(len(gold_set), k)
    idcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal_hits + 1))
    ndcg = dcg / idcg if idcg > 0 else 0.0

    complete_evidence = 1.0 if req_set.issubset(set(top_k)) else 0.0

    return {
        f"hit_rate@{k}": hit_rate,
        f"recall@{k}": recall,
        f"precision@{k}": precision,
        f"mrr@{k}": mrr,
        f"ndcg@{k}": ndcg,
        f"complete_evidence@{k}": complete_evidence,
    }


def evaluate_generation_item(
    output: dict[str, Any],
    retrieved_ids: list[str],
    gold_ids: list[str],
    answerable: bool,
) -> dict[str, Any]:
    """Compute citation validity, citation recall, and abstention metrics."""
    status = output.get("status", "")
    citations = set(output.get("citations") or [])
    retrieved_set = set(retrieved_ids)
    gold_set = set(gold_ids)

    citations_valid = citations.issubset(retrieved_set)
    citation_precision = len(citations & gold_set) / len(citations) if citations else 0.0
    citation_recall = len(citations & gold_set) / len(gold_set) if gold_set else 0.0

    abstained = status in ("insufficient_evidence", "clarification_required", "out_of_scope")
    false_refusal = 1.0 if (answerable and abstained) else 0.0
    appropriate_abstention = 1.0 if ((not answerable) and abstained) else 0.0

    return {
        "citations_valid": citations_valid,
        "citation_precision": citation_precision,
        "citation_recall": citation_recall,
        "false_refusal": false_refusal,
        "appropriate_abstention": appropriate_abstention,
    }
