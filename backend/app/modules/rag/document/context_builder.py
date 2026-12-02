"""把检索命中装配成带预算的 grounded 提示词。"""

from __future__ import annotations

from typing import Any

from .schema import RagSearchHitSchema


def build_grounded_context(
    hits: list[RagSearchHitSchema],
    question: str,
    *,
    min_score: float = 0.5,
    max_chunks: int = 5,
    max_chars: int = 6000,
    max_docs: int = 2,
    score_gap: float = 0.15,
    score_ratio: float = 0.85,
) -> tuple[list[dict[str, Any]], str | None]:
    """按分数与预算裁剪命中，生成知识库 grounding 提示。

    返回:
    - sources: 前端可展示的来源摘要（按文档聚合，受 max_docs 限制）
    - grounded: 拼好的用户侧提示；无合格命中时为 None（低分兜底）
    """
    q = (question or "").strip()
    if not q or not hits:
        return [], None

    ordered = sorted(hits, key=lambda h: h.score, reverse=True)
    eligible = [h for h in ordered if h.score >= min_score]
    if not eligible:
        return [], None

    # 相对头部再裁一刀，避免同域弱相关也进引用
    best = float(eligible[0].score)
    floor_gap = best - max(0.0, float(score_gap)) if score_gap > 0 else float("-inf")
    floor_ratio = best * float(score_ratio) if 0 < score_ratio < 1 else float("-inf")
    floor = max(float(min_score), floor_gap, floor_ratio)
    eligible = [h for h in eligible if float(h.score) >= floor]
    if not eligible:
        return [], None

    selected: list[RagSearchHitSchema] = []
    used_chars = 0
    doc_order: list[int] = []
    for hit in eligible:
        content = (hit.content or "").strip()
        if not content:
            continue
        is_new_doc = hit.document_id not in doc_order
        if is_new_doc and max_docs > 0 and len(doc_order) >= max_docs:
            # 已达文档上限：仍允许同一文档的后续高分块
            continue
        # 单块过长时截断，避免撑爆上下文
        piece = content if len(content) <= max_chars else content[: max(0, max_chars - 1)] + "…"
        # 预算：标题开销约 20 字 + 分隔
        cost = len(piece) + len(hit.title or "") + 24
        if selected and used_chars + cost > max_chars:
            break
        if is_new_doc:
            doc_order.append(hit.document_id)
        selected.append(
            RagSearchHitSchema(
                document_id=hit.document_id,
                title=hit.title,
                filename=hit.filename,
                chunk_index=hit.chunk_index,
                content=piece,
                score=hit.score,
            )
        )
        used_chars += cost
        if len(selected) >= max_chunks:
            break

    if not selected:
        return [], None

    grouped: dict[int, dict[str, Any]] = {}
    context_parts: list[str] = []
    for hit in selected:
        item = grouped.setdefault(
            hit.document_id,
            {
                "document_id": hit.document_id,
                "title": hit.title,
                "filename": hit.filename,
                "chunk_indices": [],
                "score": round(float(hit.score), 4),
            },
        )
        item["chunk_indices"].append(hit.chunk_index)
        # 同源多块时保留最高分，便于前端/调试识别主引用
        item["score"] = max(float(item.get("score") or 0.0), round(float(hit.score), 4))
        context_parts.append(f"《{hit.title}》\n{hit.content}")

    # 按首次入选顺序输出，保证主相关文档在前
    sources = [grouped[doc_id] for doc_id in doc_order if doc_id in grouped]

    grounded = (
        "你正在基于企业内部知识库回答。必须优先依据下列资料作答，不要编造资料中没有的内容；"
        "资料不足时请明确说明。使用中文，条理清晰。\n\n"
        f"【知识库资料】\n{chr(10).join('---\n' + p for p in context_parts)}\n\n"
        f"【用户问题】\n{q}"
    )
    return sources, grounded
