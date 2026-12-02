"""解析 → 切分 → 向量化 → 入库。"""

from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.setting import settings
from app.core.exceptions import CustomException
from app.core.logger import logger
from app.core.database import async_db_session

from .cleaner import clean_text
from .embedding import embed_texts
from .model import RAG_EMBEDDING_DIM, RagDocumentChunkModel, RagDocumentModel
from .parser import parse_file

STATUS_UPLOADED = 0
STATUS_PROCESSING = 1
STATUS_READY = 2
STATUS_FAILED = 3


def split_text(text: str) -> list[str]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.RAG_CHUNK_SIZE,
        chunk_overlap=settings.RAG_CHUNK_OVERLAP,
        length_function=len,
        separators=["\n\n", "\n", "。", "！", "？", "；", " ", ""],
    )
    chunks = [c.strip() for c in splitter.split_text(text) if c and c.strip()]
    return chunks or [text.strip()]


async def index_document(document_id: int) -> None:
    """独立会话执行索引，供 BackgroundTasks / create_task 调用。"""
    async with async_db_session() as db:
        await run_index(db, document_id)


async def run_index(db: AsyncSession, document_id: int) -> None:
    doc = (
        await db.execute(select(RagDocumentModel).where(RagDocumentModel.id == document_id))
    ).scalar_one_or_none()
    if not doc:
        # 常见原因：上传事务尚未提交时后台任务已启动（已在 upload 中先 commit 规避）
        logger.error("索引跳过：文档不存在 id={}（请确认上传事务已提交）", document_id)
        return

    doc.status = STATUS_PROCESSING
    doc.error_message = None
    await db.commit()

    try:
        upload_root = settings.UPLOAD_FILE_PATH.resolve()
        path = (upload_root / doc.storage_path).resolve()
        if not path.is_relative_to(upload_root):
            raise CustomException(msg="非法的存储路径")

        text = parse_file(path)
        text = clean_text(text, enabled=settings.RAG_TEXT_CLEANING_ENABLED)
        if not text.strip():
            raise CustomException(msg="清洗后无有效文本")
        chunks = split_text(text)
        vectors = await embed_texts(chunks)

        for vector in vectors:
            if len(vector) != RAG_EMBEDDING_DIM:
                raise CustomException(
                    msg=f"Embedding 维度 {len(vector)} 与 pgvector 列维度 {RAG_EMBEDDING_DIM} 不一致"
                )

        await db.execute(
            delete(RagDocumentChunkModel).where(RagDocumentChunkModel.document_id == document_id)
        )
        for idx, (content, vector) in enumerate(zip(chunks, vectors, strict=True)):
            db.add(
                RagDocumentChunkModel(
                    document_id=document_id,
                    chunk_index=idx,
                    content=content,
                    embedding=vector,
                    token_count=len(content),
                )
            )

        doc.parsed_text = text
        doc.chunk_count = len(chunks)
        doc.status = STATUS_READY
        doc.error_message = None
        await db.commit()
        logger.info("文档索引完成 id={} chunks={}", document_id, len(chunks))
    except CustomException as exc:
        await db.rollback()
        await _mark_failed(db, document_id, exc.msg)
    except Exception as exc:  # noqa: BLE001
        logger.exception("文档索引异常 id={}", document_id)
        await db.rollback()
        await _mark_failed(db, document_id, f"索引异常: {exc}")


async def _mark_failed(db: AsyncSession, document_id: int, message: str) -> None:
    doc = (
        await db.execute(select(RagDocumentModel).where(RagDocumentModel.id == document_id))
    ).scalar_one_or_none()
    if not doc:
        return
    doc.status = STATUS_FAILED
    doc.error_message = (message or "索引失败")[:500]
    doc.chunk_count = 0
    await db.execute(
        delete(RagDocumentChunkModel).where(RagDocumentChunkModel.document_id == document_id)
    )
    await db.commit()
