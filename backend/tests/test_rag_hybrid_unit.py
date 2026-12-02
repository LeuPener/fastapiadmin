"""Hybrid RRF 融合与低分过滤单测。"""

from app.modules.rag.document.hybrid import (
    filter_by_min_score,
    filter_by_relative_gap,
    fuse_rrf,
    rerank_by_query_overlap,
)
from app.modules.rag.document.schema import RagSearchHitSchema


def _hit(doc: int, chunk: int, content: str, score: float) -> RagSearchHitSchema:
    return RagSearchHitSchema(
        document_id=doc,
        title=f"t{doc}",
        filename=f"f{doc}.md",
        chunk_index=chunk,
        content=content,
        score=score,
    )


def test_fuse_rrf_prefers_overlap_and_keeps_channel_score() -> None:
    vector = [_hit(1, 0, "向量售后", 0.82), _hit(2, 0, "向量年假", 0.70)]
    keyword = [_hit(1, 0, "关键字售后更长一些", 0.91), _hit(3, 0, "关键字编号", 0.88)]
    fused = fuse_rrf(vector, keyword, top_k=3, vector_weight=0.6, keyword_weight=0.4)
    assert fused[0].document_id == 1
    assert fused[0].chunk_index == 0
    # 重叠命中取通道最高分
    assert fused[0].score == 0.91
    # 内容取更长的一侧
    assert "更长" in fused[0].content
    assert {h.document_id for h in fused} >= {1}


def test_filter_by_min_score_empty_means_fallback() -> None:
    hits = [_hit(1, 0, "弱相关", 0.12), _hit(2, 0, "也弱", 0.2)]
    assert filter_by_min_score(hits, 0.3) == []
    kept = filter_by_min_score(hits, 0.1)
    assert len(kept) == 2


def test_filter_by_relative_gap_drops_weak_same_domain() -> None:
    hits = [
        _hit(16, 0, "售后主文", 0.82),
        _hit(16, 1, "售后续", 0.78),
        _hit(18, 0, "帮助中心门户", 0.55),
        _hit(21, 0, "物流弱相关", 0.48),
    ]
    kept = filter_by_relative_gap(hits, gap=0.15, ratio=0.85)
    assert {h.document_id for h in kept} == {16}
    assert all(h.score >= 0.82 * 0.85 for h in kept)


def test_rerank_prefers_more_query_overlap() -> None:
    hits = [
        RagSearchHitSchema(
            document_id=18,
            title="帮助中心",
            filename="help.html",
            chunk_index=0,
            content="帮助中心可查询订单、物流、退款和发票问题。",
            score=0.73,
        ),
        RagSearchHitSchema(
            document_id=16,
            title="电商售后规则",
            filename="after_sales.txt",
            chunk_index=0,
            content="订单未发货时，用户可以申请取消订单并退款。已发货后需先收到商品再申请退货退款。",
            score=0.69,
        ),
    ]
    ranked = rerank_by_query_overlap("订单还没发货，可以取消并退款吗？流程是什么？", hits)
    assert ranked[0].document_id == 16
