import asyncio
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin

import aiofiles
from fastapi import BackgroundTasks, UploadFile
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.common.enums import RET
from app.config.setting import settings
from app.core.base_schema import AuthSchema, PageResultSchema
from app.core.exceptions import CustomException
from app.core.logger import logger
from app.utils.common_util import search_to_dict
from app.utils.upload_util import UploadUtil

from .crud import RagDocumentCRUD
from .embedding import embed_texts
from .model import RagDocumentChunkModel, RagDocumentModel
from .pipeline import STATUS_FAILED, STATUS_READY, STATUS_UPLOADED, index_document
from .schema import (
    RagDocumentContentSchema,
    RagDocumentCreateSchema,
    RagDocumentOutSchema,
    RagDocumentQueryParam,
    RagSearchHitSchema,
)

RAG_ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc", ".md", ".txt", ".html", ".htm"}


class RagDocumentService:
    """RAG 源文件：上传、列表、查看、索引、检索、删除。"""

    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        self.auth = auth
        self.db = db

    async def page(
        self,
        page_no: int,
        page_size: int,
        search: RagDocumentQueryParam | None = None,
        order_by: list[dict] | None = None,
    ) -> PageResultSchema[RagDocumentOutSchema]:
        offset = (page_no - 1) * page_size
        search_dict = search_to_dict(search) or {}
        keyword = search_dict.pop("keyword", None)
        if isinstance(keyword, str):
            keyword = keyword.strip() or None

        if not keyword:
            return await RagDocumentCRUD(self.auth, self.db).page(
                offset=offset,
                limit=page_size,
                order_by=order_by or [{"id": "desc"}],
                search=search_dict,
                out_schema=RagDocumentOutSchema,
            )

        crud = RagDocumentCRUD(self.auth, self.db)
        conditions = await crud._build_conditions(**search_dict)
        conditions.append(
            or_(
                RagDocumentModel.title.ilike(f"%{keyword}%"),
                RagDocumentModel.filename.ilike(f"%{keyword}%"),
            )
        )

        total = int(
            (
                await self.db.execute(
                    select(func.count(RagDocumentModel.id)).where(*conditions)
                )
            ).scalar()
            or 0
        )
        order_exprs = crud._parse_order(order_by or [{"id": "desc"}])
        rows = (
            (
                await self.db.execute(
                    select(RagDocumentModel)
                    .where(*conditions)
                    .options(
                        joinedload(RagDocumentModel.created_by),
                        joinedload(RagDocumentModel.updated_by),
                    )
                    .order_by(*order_exprs)
                    .offset(offset)
                    .limit(page_size)
                )
            )
            .scalars()
            .unique()
            .all()
        )
        return PageResultSchema(
            page_no=page_no,
            page_size=page_size,
            total=total,
            has_next=offset + page_size < total,
            items=[RagDocumentOutSchema.model_validate(row) for row in rows],
        )

    async def upload(
        self,
        *,
        base_url: str,
        file: UploadFile,
        title: str | None = None,
        background_tasks: BackgroundTasks | None = None,
    ) -> RagDocumentOutSchema:
        if not file or not file.filename:
            raise CustomException(msg="请选择要上传的文件")

        original_filename = file.filename
        if not UploadUtil.check_path_traversal(original_filename):
            raise CustomException(msg="文件名包含非法字符", data=original_filename)

        extension = UploadUtil.get_extension_from_filename(original_filename)
        if not extension:
            raise CustomException(msg="无法识别文件类型")

        ext_lower = extension.lower()
        if ext_lower not in RAG_ALLOWED_EXTENSIONS:
            raise CustomException(
                msg=f"文件类型不支持，允许的类型: {', '.join(sorted(RAG_ALLOWED_EXTENSIONS))}"
            )

        UploadUtil.check_file_size(file)

        safe_filename = UploadUtil.generate_safe_filename(original_filename, extension)
        dir_path = settings.UPLOAD_FILE_PATH.joinpath("rag", datetime.now().strftime("%Y/%m/%d"))
        dir_path.mkdir(parents=True, exist_ok=True)
        filepath = dir_path.joinpath(safe_filename)

        upload_root = settings.UPLOAD_FILE_PATH.resolve()
        filepath_abs = filepath.resolve()
        if not filepath_abs.is_relative_to(upload_root):
            raise CustomException(msg="非法的文件路径")

        file_size = 0
        chunk_size = 8 * 1024 * 1024
        async with aiofiles.open(filepath_abs, "wb") as f:
            while chunk := await file.read(chunk_size):
                file_size += len(chunk)
                await f.write(chunk)

        storage_path = str(filepath_abs.relative_to(upload_root)).replace("\\", "/")
        file_url = urljoin(base_url, f"{settings.UPLOAD_FILE_PATH.as_posix()}/{storage_path}")
        doc_title = (title or Path(original_filename).stem).strip() or Path(original_filename).stem

        data = RagDocumentCreateSchema(
            title=doc_title[:200],
            filename=original_filename[:255],
            stored_name=safe_filename,
            content_type=file.content_type,
            file_size=file_size,
            storage_path=storage_path[:500],
            file_url=(file_url[:500] if file_url else None),
            status=STATUS_UPLOADED,
            chunk_count=0,
        )
        obj = await RagDocumentCRUD(self.auth, self.db).create(data=data)
        # BackgroundTasks 在请求事务提交前就会跑；新 session 读不到未提交行，必须先 commit
        await self.db.flush()
        document_id = int(obj.id)
        await self.db.commit()
        self._schedule_index(document_id, background_tasks)
        return RagDocumentOutSchema.model_validate(obj)

    async def get_content(self, document_id: int) -> RagDocumentContentSchema:
        doc = await RagDocumentCRUD(self.auth, self.db).get(id=document_id)
        if not doc:
            raise CustomException(msg="文档不存在", code=RET.NOT_FOUND.code)

        content = (doc.parsed_text or "").strip()
        if not content and doc.status == STATUS_READY:
            rows = (
                (
                    await self.db.execute(
                        select(RagDocumentChunkModel.content)
                        .where(RagDocumentChunkModel.document_id == document_id)
                        .order_by(RagDocumentChunkModel.chunk_index.asc())
                    )
                )
                .scalars()
                .all()
            )
            content = "\n\n".join(rows)

        # 未完成向量化时仍允许查看：按需从磁盘解析，不依赖 embedding
        if not content:
            content = await self._parse_from_disk(doc)

        if not content:
            if doc.status == STATUS_FAILED:
                content = f"（解析失败）{doc.error_message or '未知错误'}"
            elif doc.status in (STATUS_UPLOADED, 1):
                content = "文档尚未完成解析，请稍后再查看"
            else:
                content = "暂无解析内容"

        return RagDocumentContentSchema(
            id=doc.id,
            title=doc.title,
            filename=doc.filename,
            status=doc.status,
            content=content,
            error_message=doc.error_message,
        )

    async def _parse_from_disk(self, doc: RagDocumentModel) -> str:
        """从已落盘源文件即时解析文本，供查看使用。"""
        from .parser import parse_file

        try:
            upload_root = settings.UPLOAD_FILE_PATH.resolve()
            path = (upload_root / doc.storage_path).resolve()
            if not path.is_relative_to(upload_root) or not path.is_file():
                return ""
            return parse_file(path)
        except CustomException as exc:
            logger.warning("按需解析失败 id={}: {}", doc.id, exc.msg)
            return ""
        except Exception as exc:  # noqa: BLE001
            logger.warning("按需解析异常 id={}: {}", doc.id, exc)
            return ""

    async def reindex(self, document_id: int, background_tasks: BackgroundTasks | None = None) -> RagDocumentOutSchema:
        doc = await RagDocumentCRUD(self.auth, self.db).get(id=document_id)
        if not doc:
            raise CustomException(msg="文档不存在", code=RET.NOT_FOUND.code)
        if doc.status not in (STATUS_FAILED, STATUS_UPLOADED):
            raise CustomException(msg="仅失败或已上传状态的文档可重试索引")

        # 文档行已在库中（不同于 upload 新建未提交），勿在 session.begin() 内手动 commit，
        # 否则事务关闭后再查询会报 closed transaction。后台 run_index 自开会话可读到该行。
        self._schedule_index(document_id, background_tasks)
        return RagDocumentOutSchema.model_validate(doc)

    async def search(self, query: str, top_k: int | None = None) -> list[RagSearchHitSchema]:
        """Hybrid（可选）→ 向量 → 关键字；统一低分过滤，空结果即低分兜底。"""
        q = (query or "").strip()
        if not q:
            raise CustomException(msg="检索内容不能为空")
        k = top_k or settings.RAG_SEARCH_TOP_K
        min_score = float(settings.RAG_MIN_HIT_SCORE)

        from .embedding import embedding_configured
        from .hybrid import filter_by_min_score, filter_by_relative_gap, fuse_rrf, rerank_by_query_overlap

        def _finalize(raw: list[RagSearchHitSchema]) -> list[RagSearchHitSchema]:
            kept = filter_by_min_score(raw, min_score)
            if not kept:
                return []
            kept = filter_by_relative_gap(
                kept,
                gap=float(settings.RAG_HIT_SCORE_GAP),
                ratio=float(settings.RAG_HIT_SCORE_RATIO),
            )
            return rerank_by_query_overlap(q, kept) if kept else kept

        if embedding_configured() and settings.RAG_HYBRID_ENABLED and settings.DATABASE_TYPE == "postgres":
            try:
                cand = max(k * max(1, int(settings.RAG_HYBRID_CANDIDATE_MULTIPLIER)), k)
                vector_hits = await self._vector_search(q, cand)
                keyword_hits = await self._keyword_search(q, cand)
                fused = fuse_rrf(
                    vector_hits,
                    keyword_hits,
                    top_k=k,
                    vector_weight=float(settings.RAG_HYBRID_VECTOR_WEIGHT),
                    keyword_weight=float(settings.RAG_HYBRID_KEYWORD_WEIGHT),
                )
                kept = _finalize(fused)
                if kept:
                    return kept
                # 融合后全低于阈值 → 低分兜底（不返回弱相关）
                logger.info("Hybrid 命中均低于阈值 {:.2f}，低分兜底为空结果", min_score)
                return []
            except CustomException as exc:
                logger.warning("Hybrid 向量侧不可用，回退关键字: {}", exc.msg)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Hybrid 异常，回退单路检索: {}", exc)

        if embedding_configured():
            try:
                vector_hits = await self._vector_search(q, k)
                # 置信度：真实语义模型通常更高；local:hash 绝对分偏低，用较低阈值 + 相对领先
                if vector_hits and _vector_hits_confident(vector_hits):
                    kept = _finalize(vector_hits)
                    if kept:
                        return kept
                    logger.info("向量命中均低于阈值 {:.2f}，低分兜底为空结果", min_score)
                    return []
            except CustomException as exc:
                logger.warning("向量检索不可用，回退关键字: {}", exc.msg)
            except Exception as exc:  # noqa: BLE001
                logger.warning("向量检索异常，回退关键字: {}", exc)

        keyword_hits = await self._keyword_search(q, k)
        kept = _finalize(keyword_hits)
        if not kept and keyword_hits:
            logger.info("关键字命中均低于阈值 {:.2f}，低分兜底为空结果", min_score)
        return kept

    async def _vector_search(self, query: str, top_k: int) -> list[RagSearchHitSchema]:
        if settings.DATABASE_TYPE != "postgres":
            logger.warning(
                "向量检索主路径仅支持 Postgres+pgvector，当前 DATABASE_TYPE={}",
                settings.DATABASE_TYPE,
            )
            raise CustomException(msg="当前数据库不支持 pgvector 向量检索")

        query_vec = (await embed_texts([query]))[0]
        distance = RagDocumentChunkModel.embedding.cosine_distance(query_vec)
        score_expr = (1 - distance).label("score")
        rows = (
            (
                await self.db.execute(
                    select(
                        RagDocumentChunkModel.document_id,
                        RagDocumentModel.title,
                        RagDocumentModel.filename,
                        RagDocumentChunkModel.chunk_index,
                        RagDocumentChunkModel.content,
                        score_expr,
                    )
                    .join(RagDocumentModel, RagDocumentModel.id == RagDocumentChunkModel.document_id)
                    .where(
                        RagDocumentModel.is_deleted.is_(False),
                        RagDocumentModel.status == STATUS_READY,
                        RagDocumentChunkModel.embedding.is_not(None),
                    )
                    .order_by(distance)
                    .limit(top_k)
                )
            )
            .all()
        )
        return [
            RagSearchHitSchema(
                document_id=int(r.document_id),
                title=r.title,
                filename=r.filename,
                chunk_index=int(r.chunk_index),
                content=r.content,
                score=float(r.score or 0.0),
            )
            for r in rows
        ]

    async def _keyword_search(self, query: str, top_k: int) -> list[RagSearchHitSchema]:
        """无向量时：按标题/文件名/正文关键字匹配上传文档。"""
        tokens = _extract_tokens(query)

        # 先查已切分 chunk
        chunk_rows = (
            (
                await self.db.execute(
                    select(
                        RagDocumentChunkModel.document_id,
                        RagDocumentModel.title,
                        RagDocumentModel.filename,
                        RagDocumentChunkModel.chunk_index,
                        RagDocumentChunkModel.content,
                    )
                    .join(RagDocumentModel, RagDocumentModel.id == RagDocumentChunkModel.document_id)
                    .where(
                        RagDocumentModel.is_deleted.is_(False),
                        RagDocumentModel.status == STATUS_READY,
                    )
                )
            )
            .all()
        )
        scored: list[RagSearchHitSchema] = []
        for r in chunk_rows:
            score = _keyword_score(
                tokens, r.content, title=r.title or "", filename=r.filename or ""
            )
            # Hybrid 候选阶段可略低于最终阈值，最终由 filter_by_min_score 裁剪
            if score < max(0.05, float(settings.RAG_MIN_HIT_SCORE) * 0.5):
                continue
            scored.append(
                RagSearchHitSchema(
                    document_id=int(r.document_id),
                    title=r.title,
                    filename=r.filename,
                    chunk_index=int(r.chunk_index),
                    content=r.content,
                    score=score,
                )
            )

        # 再覆盖未向量化但已上传的源文件（按需解析）
        docs = (
            (
                await self.db.execute(
                    select(RagDocumentModel).where(
                        RagDocumentModel.is_deleted.is_(False),
                        RagDocumentModel.status.in_([STATUS_UPLOADED, STATUS_READY, STATUS_FAILED]),
                    )
                )
            )
            .scalars()
            .all()
        )
        seen_docs = {h.document_id for h in scored}
        for doc in docs:
            if doc.id in seen_docs:
                continue
            body = (doc.parsed_text or "").strip() or await self._parse_from_disk(doc)
            if not body:
                continue
            score = _keyword_score(
                tokens, body, title=doc.title or "", filename=doc.filename or ""
            )
            if score < max(0.05, float(settings.RAG_MIN_HIT_SCORE) * 0.5):
                continue
            # 截取相关片段
            snippet = _pick_snippet(body, tokens, max_len=600)
            scored.append(
                RagSearchHitSchema(
                    document_id=int(doc.id),
                    title=doc.title,
                    filename=doc.filename,
                    chunk_index=0,
                    content=snippet,
                    score=score,
                )
            )
            seen_docs.add(doc.id)

        scored.sort(key=lambda x: x.score, reverse=True)
        return scored[:top_k]

    async def delete(self, ids: list[int]) -> None:
        if not ids:
            raise CustomException(msg="删除失败，删除对象不能为空")

        crud = RagDocumentCRUD(self.auth, self.db)
        docs = await crud.get_list(search={"id": ("in", ids)})
        doc_map = {d.id: d for d in docs}
        for nid in ids:
            if nid not in doc_map:
                raise CustomException(msg="删除失败，该数据不存在")

        await self.db.execute(
            delete(RagDocumentChunkModel).where(RagDocumentChunkModel.document_id.in_(ids))
        )

        upload_root = settings.UPLOAD_FILE_PATH.resolve()
        for doc in docs:
            try:
                path = (upload_root / doc.storage_path).resolve()
                if path.is_relative_to(upload_root) and path.is_file():
                    path.unlink(missing_ok=True)
            except OSError as exc:
                logger.warning("清理 RAG 源文件失败 id={} path={}: {}", doc.id, doc.storage_path, exc)

        await crud.delete(ids=ids)

    def _schedule_index(self, document_id: int, background_tasks: BackgroundTasks | None) -> None:
        if background_tasks is not None:
            background_tasks.add_task(index_document, document_id)
        else:
            asyncio.create_task(index_document(document_id))


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(y * y for y in b) ** 0.5
    if na == 0 or nb == 0:
        return 0.0
    return float(dot / (na * nb))


def _vector_hits_confident(hits: list[RagSearchHitSchema]) -> bool:
    """判断向量命中是否足够可靠，避免噪声回落到关键字检索。"""
    if not hits:
        return False
    top = hits[0].score
    if top >= 0.35:
        return True
    # local:hash 等弱向量：要求正分且明显领先第二名
    if top < 0.12:
        return False
    if len(hits) == 1:
        return True
    return (top - hits[1].score) >= 0.04


_QUERY_STOPWORDS = {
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
    "我们",
    "你们",
    "他们",
    "请问",
    "帮忙",
}


def _extract_tokens(query: str) -> list[str]:
    """从查询提取关键字：中文按二字滑动窗口，英文按词；过滤口语虚词。"""
    import re

    tokens: list[str] = []
    for part in re.findall(r"[\u4e00-\u9fff]+|[A-Za-z0-9_]+", query):
        if re.fullmatch(r"[\u4e00-\u9fff]+", part):
            if len(part) <= 2:
                tokens.append(part)
            else:
                tokens.extend(part[i : i + 2] for i in range(len(part) - 1))
        elif len(part) >= 2:
            tokens.append(part)
    seen: set[str] = set()
    uniq: list[str] = []
    for t in tokens:
        if t in _QUERY_STOPWORDS or t in seen:
            continue
        seen.add(t)
        uniq.append(t)
    return uniq or ([query.strip()] if query.strip() else [])


def _keyword_score(tokens: list[str], text: str, *, title: str = "", filename: str = "") -> float:
    """关键字相关分 = 命中 token 比例；标题/文件名命中额外加权。"""
    if not tokens or not text:
        return 0.0
    lower = text.lower()
    head = f"{title} {filename}".lower()
    hit = 0
    head_hit = 0
    for t in tokens:
        tl = t.lower()
        if tl in lower:
            hit += 1
        if tl in head:
            head_hit += 1
    if hit == 0 and head_hit == 0:
        return 0.0
    ratio = hit / len(tokens)
    if head_hit:
        ratio = min(1.0, ratio + 0.25)
    return ratio


def _pick_snippet(text: str, tokens: list[str], max_len: int = 600) -> str:
    if not text:
        return ""
    lower = text.lower()
    pos = -1
    for t in tokens:
        idx = lower.find(t.lower())
        if idx >= 0:
            pos = idx
            break
    if pos < 0:
        return text[:max_len]
    start = max(0, pos - 80)
    end = min(len(text), start + max_len)
    snippet = text[start:end]
    if start > 0:
        snippet = "…" + snippet
    if end < len(text):
        snippet = snippet + "…"
    return snippet
