"""对话 retrieve-first / RAG_SOURCES 帧单测。"""

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

from app.modules.ai.chat.service import ChatService
from app.modules.rag.document.schema import RagSearchHitSchema


def test_ground_with_rag_builds_sources() -> None:
    auth = MagicMock()
    svc = ChatService(auth)

    hits = [
        RagSearchHitSchema(
            document_id=1,
            title="手册",
            filename="a.md",
            chunk_index=0,
            content="请假需要提前申请",
            score=0.9,
        ),
        RagSearchHitSchema(
            document_id=1,
            title="手册",
            filename="a.md",
            chunk_index=1,
            content="病假需提交证明",
            score=0.8,
        ),
    ]

    async def _run() -> tuple:
        with patch("app.modules.ai.chat.service.async_db_session", create=True):
            with patch(
                "app.modules.rag.document.service.RagDocumentService.search",
                new=AsyncMock(return_value=hits),
            ):
                # patch the import path used inside _ground_with_rag
                with patch("app.core.database.async_db_session") as mock_session_factory:
                    mock_db = MagicMock()
                    mock_cm = MagicMock()
                    mock_cm.__aenter__ = AsyncMock(return_value=mock_db)
                    mock_cm.__aexit__ = AsyncMock(return_value=None)
                    mock_session_factory.return_value = mock_cm

                    with patch(
                        "app.modules.rag.document.service.RagDocumentService"
                    ) as mock_svc_cls:
                        mock_svc_cls.return_value.search = AsyncMock(return_value=hits)
                        return await svc._ground_with_rag("请假流程？")

    sources, grounded = asyncio.run(_run())

    assert sources
    assert sources[0]["document_id"] == 1
    assert 0 in sources[0]["chunk_indices"]
    assert grounded and "请假需要提前申请" in grounded
    assert "【用户问题】" in grounded


def test_ground_with_rag_no_hit() -> None:
    auth = MagicMock()
    svc = ChatService(auth)

    async def _run() -> tuple:
        with patch("app.core.database.async_db_session") as mock_session_factory:
            mock_db = MagicMock()
            mock_cm = MagicMock()
            mock_cm.__aenter__ = AsyncMock(return_value=mock_db)
            mock_cm.__aexit__ = AsyncMock(return_value=None)
            mock_session_factory.return_value = mock_cm
            with patch("app.modules.rag.document.service.RagDocumentService") as mock_svc_cls:
                mock_svc_cls.return_value.search = AsyncMock(return_value=[])
                return await svc._ground_with_rag("无关问题")

    sources, grounded = asyncio.run(_run())
    assert sources == []
    assert grounded is None


def test_rag_sources_frame_format() -> None:
    payload = {
        "sources": [
            {"document_id": 1, "title": "手册", "filename": "a.md", "chunk_indices": [0, 1]}
        ]
    }
    frame = "[RAG_SOURCES]" + json.dumps(payload, ensure_ascii=False)
    assert frame.startswith("[RAG_SOURCES]")
    body = json.loads(frame[len("[RAG_SOURCES]") :])
    assert body["sources"][0]["document_id"] == 1
