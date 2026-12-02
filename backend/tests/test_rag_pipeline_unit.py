"""RAG 切分与索引流水线单测（假 embedding）。"""

from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from app.modules.rag.document.pipeline import STATUS_FAILED, STATUS_READY, run_index, split_text


def test_split_text_respects_chunk_size(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import setting as setting_mod

    monkeypatch.setattr(setting_mod.settings, "RAG_CHUNK_SIZE", 20)
    monkeypatch.setattr(setting_mod.settings, "RAG_CHUNK_OVERLAP", 5)
    text = "一二三四五六七八九十" * 5
    chunks = split_text(text)
    assert len(chunks) >= 2
    assert all(len(c) <= 30 for c in chunks)


@pytest.mark.asyncio
async def test_run_index_ready_with_fake_embed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import setting as setting_mod
    from app.modules.rag.document import pipeline as pipeline_mod
    from app.modules.rag.document.model import RagDocumentChunkModel, RagDocumentModel

    monkeypatch.setattr(setting_mod.settings, "UPLOAD_FILE_PATH", tmp_path)
    monkeypatch.setattr(setting_mod.settings, "EMBEDDING_DIMENSIONS", 4)
    monkeypatch.setattr(setting_mod.settings, "RAG_CHUNK_SIZE", 50)
    monkeypatch.setattr(setting_mod.settings, "RAG_CHUNK_OVERLAP", 0)
    monkeypatch.setattr(setting_mod.settings, "RAG_TEXT_CLEANING_ENABLED", True)
    monkeypatch.setattr(pipeline_mod, "RAG_EMBEDDING_DIM", 4, raising=False)
    import app.modules.rag.document.model as rag_model

    monkeypatch.setattr(rag_model, "RAG_EMBEDDING_DIM", 4)

    file_path = tmp_path / "demo.txt"
    # 含噪声：实体与多余空行；清洗后应进入 parsed_text / chunk
    file_path.write_text(
        "这是一段足够长的测试文本，用于验证切分和入库。&nbsp;\n\n\n\n" * 3,
        encoding="utf-8",
    )

    class _Doc:
        id = 1
        storage_path = "demo.txt"
        status = 0
        error_message = None
        parsed_text = None
        chunk_count = 0

    doc = _Doc()
    added: list[object] = []

    class _Result:
        def __init__(self, value):
            self._value = value

        def scalar_one_or_none(self):
            return self._value

    class _Session:
        async def execute(self, *_a, **_k):
            return _Result(doc)

        async def commit(self):
            return None

        async def rollback(self):
            return None

        def add(self, obj):
            added.append(obj)

    async def fake_embed(texts: list[str]):
        return [[0.1, 0.2, 0.3, 0.4] for _ in texts]

    with patch.object(pipeline_mod, "embed_texts", AsyncMock(side_effect=fake_embed)):
        await run_index(_Session(), 1)  # type: ignore[arg-type]

    assert doc.status == STATUS_READY
    assert doc.chunk_count >= 1
    assert doc.parsed_text
    assert "&nbsp;" not in (doc.parsed_text or "")
    assert "\n\n\n" not in (doc.parsed_text or "")
    assert added
    assert all(isinstance(x, RagDocumentChunkModel) for x in added)
    assert all("&nbsp;" not in getattr(x, "content", "") for x in added)


@pytest.mark.asyncio
async def test_run_index_cleaning_empty_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import setting as setting_mod

    monkeypatch.setattr(setting_mod.settings, "UPLOAD_FILE_PATH", tmp_path)
    monkeypatch.setattr(setting_mod.settings, "RAG_TEXT_CLEANING_ENABLED", True)
    (tmp_path / "noise.txt").write_text("<br>&nbsp;\n\n", encoding="utf-8")

    class _Doc:
        id = 3
        storage_path = "noise.txt"
        status = 0
        error_message = None
        parsed_text = None
        chunk_count = 0

    doc = _Doc()

    class _Result:
        def __init__(self, value):
            self._value = value

        def scalar_one_or_none(self):
            return self._value

    class _Session:
        async def execute(self, *_a, **_k):
            return _Result(doc)

        async def commit(self):
            return None

        async def rollback(self):
            return None

        def add(self, *_a, **_k):
            return None

    await run_index(_Session(), 3)  # type: ignore[arg-type]
    assert doc.status == STATUS_FAILED
    assert "清洗" in (doc.error_message or "")


@pytest.mark.asyncio
async def test_run_index_cleaning_disabled_keeps_tags(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import setting as setting_mod
    from app.modules.rag.document import pipeline as pipeline_mod

    monkeypatch.setattr(setting_mod.settings, "UPLOAD_FILE_PATH", tmp_path)
    monkeypatch.setattr(setting_mod.settings, "EMBEDDING_DIMENSIONS", 4)
    monkeypatch.setattr(setting_mod.settings, "RAG_CHUNK_SIZE", 200)
    monkeypatch.setattr(setting_mod.settings, "RAG_CHUNK_OVERLAP", 0)
    monkeypatch.setattr(setting_mod.settings, "RAG_TEXT_CLEANING_ENABLED", False)
    import app.modules.rag.document.model as rag_model

    monkeypatch.setattr(rag_model, "RAG_EMBEDDING_DIM", 4)
    monkeypatch.setattr(pipeline_mod, "RAG_EMBEDDING_DIM", 4)

    (tmp_path / "raw.txt").write_text("保留<br>标签正文内容足够长。", encoding="utf-8")

    class _Doc:
        id = 4
        storage_path = "raw.txt"
        status = 0
        error_message = None
        parsed_text = None
        chunk_count = 0

    doc = _Doc()
    added: list[object] = []

    class _Result:
        def __init__(self, value):
            self._value = value

        def scalar_one_or_none(self):
            return self._value

    class _Session:
        async def execute(self, *_a, **_k):
            return _Result(doc)

        async def commit(self):
            return None

        async def rollback(self):
            return None

        def add(self, obj):
            added.append(obj)

    async def fake_embed(texts: list[str]):
        return [[0.1, 0.2, 0.3, 0.4] for _ in texts]

    with patch.object(pipeline_mod, "embed_texts", AsyncMock(side_effect=fake_embed)):
        await run_index(_Session(), 4)  # type: ignore[arg-type]

    assert doc.status == STATUS_READY
    assert "<br>" in (doc.parsed_text or "")


@pytest.mark.asyncio
async def test_run_index_failed_without_embedding_model(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import setting as setting_mod
    from app.modules.rag.document import pipeline as pipeline_mod

    monkeypatch.setattr(setting_mod.settings, "UPLOAD_FILE_PATH", tmp_path)
    file_path = tmp_path / "demo.txt"
    file_path.write_text("有效文本内容", encoding="utf-8")

    class _Doc:
        id = 2
        storage_path = "demo.txt"
        status = 0
        error_message = None
        parsed_text = None
        chunk_count = 0

    doc = _Doc()

    class _Result:
        def __init__(self, value):
            self._value = value

        def scalar_one_or_none(self):
            return self._value

    class _Session:
        async def execute(self, *_a, **_k):
            return _Result(doc)

        async def commit(self):
            return None

        async def rollback(self):
            return None

        def add(self, *_a, **_k):
            return None

    async def boom(_texts):
        from app.core.exceptions import CustomException

        raise CustomException(msg="未配置 OPENAI_EMBEDDING_MODEL，无法向量化")

    with patch.object(pipeline_mod, "embed_texts", AsyncMock(side_effect=boom)):
        await run_index(_Session(), 2)  # type: ignore[arg-type]

    assert doc.status == STATUS_FAILED
    assert "OPENAI_EMBEDDING_MODEL" in (doc.error_message or "")
