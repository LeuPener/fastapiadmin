"""Context Builder 预算与低分裁剪单测。"""

from app.modules.rag.document.context_builder import build_grounded_context
from app.modules.rag.document.schema import RagSearchHitSchema


def _hit(doc: int, chunk: int, content: str, score: float, title: str = "手册") -> RagSearchHitSchema:
    return RagSearchHitSchema(
        document_id=doc,
        title=title,
        filename="a.md",
        chunk_index=chunk,
        content=content,
        score=score,
    )


def test_build_grounded_context_filters_low_score() -> None:
    sources, grounded = build_grounded_context(
        [_hit(1, 0, "弱相关", 0.1)],
        "请假？",
        min_score=0.5,
        max_chunks=5,
        max_chars=6000,
    )
    assert sources == []
    assert grounded is None


def test_build_grounded_context_rejects_unrelated_mid_band() -> None:
    """无关问句在同域小库常见 0.35~0.45 分带，不得误 grounded。"""
    hits = [
        _hit(21, 0, "物流说明", 0.39, title="物流"),
        _hit(16, 0, "售后规则", 0.38, title="售后"),
    ]
    sources, grounded = build_grounded_context(
        hits,
        "今天天气怎么样",
        min_score=0.5,
        max_chunks=5,
        max_chars=6000,
    )
    assert sources == []
    assert grounded is None


def test_build_grounded_context_respects_chunk_and_char_budget() -> None:
    hits = [
        _hit(1, 0, "A" * 100, 0.95),
        _hit(1, 1, "B" * 100, 0.9),
        _hit(2, 0, "C" * 100, 0.85),
    ]
    sources, grounded = build_grounded_context(
        hits,
        "流程？",
        min_score=0.3,
        max_chunks=2,
        max_chars=6000,
    )
    assert grounded is not None
    assert "【用户问题】" in grounded
    assert "AAA" in grounded
    # 最多两块
    total_chunks = sum(len(s["chunk_indices"]) for s in sources)
    assert total_chunks == 2


def test_build_grounded_context_truncates_long_chunk() -> None:
    sources, grounded = build_grounded_context(
        [_hit(1, 0, "X" * 5000, 0.99)],
        "问",
        min_score=0.3,
        max_chunks=5,
        max_chars=200,
    )
    assert sources
    assert grounded is not None
    assert "…" in grounded
    assert len(grounded) < 5000


def test_build_grounded_context_caps_docs_and_relative_gap() -> None:
    hits = [
        _hit(16, 0, "未发货可取消退款", 0.9, title="售后"),
        _hit(16, 1, "退款原路返回", 0.88, title="售后"),
        _hit(18, 0, "帮助中心入口", 0.72, title="帮助中心"),
        _hit(21, 0, "物流查询", 0.5, title="物流"),
    ]
    sources, grounded = build_grounded_context(
        hits,
        "未发货怎么退款？",
        min_score=0.3,
        max_chunks=5,
        max_chars=6000,
        max_docs=2,
        score_gap=0.15,
        score_ratio=0.85,
    )
    assert grounded is not None
    # 0.5 相对头部过弱被裁；帮助中心 0.72 仍可能过 gap/ratio，但 max_docs=2 且售后两块优先
    assert [s["document_id"] for s in sources] == [16]
    assert sources[0]["score"] >= 0.88
