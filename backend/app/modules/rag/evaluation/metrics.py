"""检索命中判定与 Hit@K / MRR。"""

from __future__ import annotations

from typing import Any


def normalize_gold_targets(raw: Any) -> list[dict[str, Any]]:
    """将 gold_targets 规范为 [{document_id:int, chunk_index?:int}]。"""
    if not raw:
        return []
    if not isinstance(raw, list):
        return []
    out: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        doc_id = item.get("document_id")
        try:
            doc_id_i = int(doc_id)
        except (TypeError, ValueError):
            continue
        entry: dict[str, Any] = {"document_id": doc_id_i}
        if item.get("chunk_index") is not None:
            try:
                entry["chunk_index"] = int(item["chunk_index"])
            except (TypeError, ValueError):
                pass
        out.append(entry)
    return out


def match_hit(
    retrieved: list[dict[str, Any]],
    gold_targets: list[dict[str, Any]],
) -> tuple[bool, int | None]:
    """返回 (是否命中, 首次命中排名从1起)。"""
    if not retrieved or not gold_targets:
        return False, None
    for idx, hit in enumerate(retrieved, start=1):
        try:
            doc_id = int(hit.get("document_id"))
        except (TypeError, ValueError, AttributeError):
            continue
        chunk = hit.get("chunk_index")
        chunk_i: int | None
        try:
            chunk_i = int(chunk) if chunk is not None else None
        except (TypeError, ValueError):
            chunk_i = None
        for gold in gold_targets:
            if gold.get("document_id") != doc_id:
                continue
            if "chunk_index" in gold and gold["chunk_index"] is not None:
                if chunk_i is None or int(gold["chunk_index"]) != chunk_i:
                    continue
            return True, idx
    return False, None


def aggregate_retrieval_metrics(per_case: list[tuple[bool, int | None]]) -> tuple[float, float]:
    """计算 Hit@K 与 MRR。per_case: [(hit, rank|None), ...]。"""
    n = len(per_case)
    if n == 0:
        return 0.0, 0.0
    hits = sum(1 for hit, _ in per_case if hit)
    mrr_sum = 0.0
    for hit, rank in per_case:
        if hit and rank and rank > 0:
            mrr_sum += 1.0 / float(rank)
    return hits / n, mrr_sum / n
