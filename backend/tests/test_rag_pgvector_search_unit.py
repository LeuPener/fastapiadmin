"""pgvector 检索路径单元测试（假 DB / 假 embedding）。"""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.modules.rag.document import service as service_mod
from app.modules.rag.document.schema import RagSearchHitSchema
from app.modules.rag.document.service import RagDocumentService


@pytest.mark.asyncio
async def test_search_hybrid_merges_vector_and_keyword(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import setting as setting_mod

    monkeypatch.setattr(setting_mod.settings, "DATABASE_TYPE", "postgres")
    monkeypatch.setattr(setting_mod.settings, "RAG_HYBRID_ENABLED", True)
    monkeypatch.setattr(setting_mod.settings, "RAG_MIN_HIT_SCORE", 0.3)
    monkeypatch.setattr(setting_mod.settings, "RAG_HYBRID_CANDIDATE_MULTIPLIER", 2)
    monkeypatch.setattr(
        "app.modules.rag.document.embedding.embedding_configured",
        lambda: True,
    )

    svc = RagDocumentService(auth=SimpleNamespace(), db=AsyncMock())
    vector_hits = [
        RagSearchHitSchema(
            document_id=1, title="手册", filename="a.md", chunk_index=0, content="售后", score=0.8
        )
    ]
    keyword_hits = [
        RagSearchHitSchema(
            document_id=1, title="手册", filename="a.md", chunk_index=0, content="售后细则", score=0.9
        ),
        RagSearchHitSchema(
            document_id=9, title="编号", filename="b.md", chunk_index=0, content="SO-001", score=0.85
        ),
    ]
    svc._vector_search = AsyncMock(return_value=vector_hits)  # type: ignore[method-assign]
    svc._keyword_search = AsyncMock(return_value=keyword_hits)  # type: ignore[method-assign]

    hits = await svc.search("售后 SO-001", top_k=5)
    assert hits
    assert hits[0].document_id == 1
    assert any(h.document_id == 9 for h in hits) or hits[0].score >= 0.8


@pytest.mark.asyncio
async def test_search_low_score_returns_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import setting as setting_mod

    monkeypatch.setattr(setting_mod.settings, "DATABASE_TYPE", "postgres")
    monkeypatch.setattr(setting_mod.settings, "RAG_HYBRID_ENABLED", True)
    monkeypatch.setattr(setting_mod.settings, "RAG_MIN_HIT_SCORE", 0.3)
    monkeypatch.setattr(
        "app.modules.rag.document.embedding.embedding_configured",
        lambda: True,
    )
    svc = RagDocumentService(auth=SimpleNamespace(), db=AsyncMock())
    weak = [
        RagSearchHitSchema(
            document_id=1, title="t", filename="a.md", chunk_index=0, content="x", score=0.1
        )
    ]
    svc._vector_search = AsyncMock(return_value=weak)  # type: ignore[method-assign]
    svc._keyword_search = AsyncMock(return_value=weak)  # type: ignore[method-assign]
    assert await svc.search("无关", top_k=3) == []


@pytest.mark.asyncio
async def test_vector_search_requires_postgres(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import setting as setting_mod

    monkeypatch.setattr(setting_mod.settings, "DATABASE_TYPE", "mysql")
    svc = RagDocumentService(auth=SimpleNamespace(), db=AsyncMock())
    with pytest.raises(Exception) as exc:
        await svc._vector_search("年假", 3)
    assert "pgvector" in str(exc.value)


@pytest.mark.asyncio
async def test_vector_search_orders_by_sql_score(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import setting as setting_mod

    monkeypatch.setattr(setting_mod.settings, "DATABASE_TYPE", "postgres")
    monkeypatch.setattr(
        service_mod,
        "embed_texts",
        AsyncMock(return_value=[[0.1] * 4]),
    )

    row = SimpleNamespace(
        document_id=17,
        title="cleaning_smoke",
        filename="cleaning_smoke.txt",
        chunk_index=0,
        content="售后规则",
        score=0.88,
    )

    result = MagicMock()
    result.all.return_value = [row]
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result)

    svc = RagDocumentService(auth=SimpleNamespace(), db=db)
    hits = await svc._vector_search("售后", 5)
    assert len(hits) == 1
    assert hits[0].document_id == 17
    assert hits[0].score == pytest.approx(0.88)
    db.execute.assert_awaited()
