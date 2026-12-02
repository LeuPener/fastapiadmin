"""向量 + 关键字 Hybrid 融合（加权 Reciprocal Rank Fusion）。"""

from __future__ import annotations

import re

from .schema import RagSearchHitSchema


def hit_key(hit: RagSearchHitSchema) -> tuple[int, int]:
    return (hit.document_id, hit.chunk_index)


_RERANK_STOP = {
    "怎么",
    "怎样",
    "如何",
    "什么",
    "哪些",
    "是否",
    "可以",
    "一下",
    "这个",
    "那个",
    "请问",
    "需要",
    "进行",
}


def _rerank_tokens(query: str) -> list[str]:
    tokens: list[str] = []
    for part in re.findall(r"[\u4e00-\u9fff]+|[A-Za-z0-9_]+", query or ""):
        if re.fullmatch(r"[\u4e00-\u9fff]+", part):
            if len(part) <= 2:
                tokens.append(part)
            else:
                tokens.extend(part[i : i + 2] for i in range(len(part) - 1))
                if len(part) >= 4:
                    tokens.append(part)  # 整段中文短语加分
        elif len(part) >= 2:
            tokens.append(part.lower())
    seen: set[str] = set()
    out: list[str] = []
    for t in tokens:
        if t in _RERANK_STOP or t in seen:
            continue
        seen.add(t)
        out.append(t)
    return out


def rerank_by_query_overlap(
    query: str,
    hits: list[RagSearchHitSchema],
    *,
    token_boost: float = 0.02,
    phrase_boost: float = 0.04,
) -> list[RagSearchHitSchema]:
    """在融合结果上做轻量词法重排：查询词/短语命中越多越靠前。

    用于缓解「门户/摘要页」语义分略高、但正文更贴题的权威文档排第二的问题。
    """
    if not hits:
        return []
    tokens = _rerank_tokens(query)
    if not tokens:
        return list(hits)

    rescored: list[tuple[float, RagSearchHitSchema]] = []
    for hit in hits:
        blob = f"{hit.title or ''}\n{hit.content or ''}"
        blob_l = blob.lower()
        boost = 0.0
        for tok in tokens:
            needle = tok.lower()
            if needle in blob_l:
                boost += phrase_boost if len(tok) >= 4 else token_boost
        # 同分时略偏向内容更完整的块
        boost += min(0.02, len(hit.content or "") / 5000.0)
        rescored.append((float(hit.score) + boost, hit))

    rescored.sort(key=lambda x: x[0], reverse=True)
    return [
        RagSearchHitSchema(
            document_id=h.document_id,
            title=h.title,
            filename=h.filename,
            chunk_index=h.chunk_index,
            content=h.content,
            score=round(score, 6),
        )
        for score, h in rescored
    ]


def fuse_rrf(
    vector_hits: list[RagSearchHitSchema],
    keyword_hits: list[RagSearchHitSchema],
    *,
    top_k: int,
    vector_weight: float = 0.6,
    keyword_weight: float = 0.4,
    rrf_k: int = 60,
) -> list[RagSearchHitSchema]:
    """按加权 RRF 排序合并两路召回。

    返回的 ``score`` 取各路原始分的最大值，便于统一低分阈值；
    排序本身使用 RRF，兼顾语义与字面命中。
    """
    rrf_scores: dict[tuple[int, int], float] = {}
    channel_scores: dict[tuple[int, int], float] = {}
    best: dict[tuple[int, int], RagSearchHitSchema] = {}

    def _accumulate(hits: list[RagSearchHitSchema], weight: float) -> None:
        if weight <= 0:
            return
        for rank, hit in enumerate(hits):
            key = hit_key(hit)
            rrf_scores[key] = rrf_scores.get(key, 0.0) + weight / (rrf_k + rank + 1)
            channel_scores[key] = max(channel_scores.get(key, 0.0), float(hit.score))
            prev = best.get(key)
            if prev is None or len(hit.content) > len(prev.content):
                best[key] = hit

    _accumulate(vector_hits, vector_weight)
    _accumulate(keyword_hits, keyword_weight)

    ordered = sorted(rrf_scores.items(), key=lambda kv: kv[1], reverse=True)
    fused: list[RagSearchHitSchema] = []
    for key, _rrf in ordered:
        src = best[key]
        fused.append(
            RagSearchHitSchema(
                document_id=src.document_id,
                title=src.title,
                filename=src.filename,
                chunk_index=src.chunk_index,
                content=src.content,
                score=float(channel_scores[key]),
            )
        )
        if len(fused) >= top_k:
            break
    return fused


def filter_by_min_score(
    hits: list[RagSearchHitSchema],
    min_score: float,
) -> list[RagSearchHitSchema]:
    """丢弃低于阈值的命中；空列表表示应走低分兜底（不用知识库）。"""
    if min_score <= 0:
        return list(hits)
    return [h for h in hits if h.score >= min_score]


def filter_by_relative_gap(
    hits: list[RagSearchHitSchema],
    *,
    gap: float = 0.15,
    ratio: float = 0.85,
) -> list[RagSearchHitSchema]:
    """相对头部命中做二次裁剪，丢掉「过了绝对阈值但仍明显弱」的块。

    小库 + 同域文档时，无关问句也可能全体落在中等分带；相对裁剪只去掉「明显弱于头部」
    的块，不能替代足够高的绝对 ``min_score``。
    保留：``score >= best - gap`` 且 ``score >= best * ratio``。
    """
    if not hits:
        return []
    if gap <= 0 and (ratio <= 0 or ratio >= 1):
        return list(hits)

    best = max(float(h.score) for h in hits)
    floor_gap = best - max(0.0, float(gap)) if gap > 0 else float("-inf")
    floor_ratio = best * float(ratio) if 0 < ratio < 1 else float("-inf")
    floor = max(floor_gap, floor_ratio)
    return [h for h in hits if float(h.score) >= floor]
