from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config.setting import settings
from app.core.base_schema import AuthSchema, PageResultSchema
from app.core.database import async_db_session
from app.core.exceptions import CustomException
from app.core.logger import logger
from app.modules.rag.document.context_builder import build_grounded_context
from app.modules.rag.document.schema import RagSearchHitSchema
from app.modules.rag.document.service import RagDocumentService
from app.utils.common_util import search_to_dict

from .crud import RagEvalCaseCRUD, RagEvalRunCRUD
from .judge import average_scores, build_judge_prompt, parse_judge_response
from .llm import generate_answer, judge_scores
from .metrics import aggregate_retrieval_metrics, match_hit, normalize_gold_targets
from .model import RagEvalCaseModel, RagEvalRunItemModel, RagEvalRunModel
from .schema import (
    EvalCaseCreateSchema,
    EvalCaseImportSchema,
    EvalCaseOutSchema,
    EvalCaseQueryParam,
    EvalCaseUpdateSchema,
    EvalRunOutSchema,
    EvalRunRequestSchema,
)

JUDGE_PROMPT_VERSION = "rag-eval-judge-v1"
MAX_EVAL_CASES = 50
Mode = Literal["retrieval", "generation", "both"]


@dataclass(frozen=True)
class _CaseSnapshot:
    """Detached case fields so LLM work never sits inside an open DB transaction."""

    id: int
    question: str
    gold_targets: list | dict | None
    reference_answer: str | None


class RagEvalService:
    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        self.auth = auth
        self.db = db

    # ── 题集 CRUD ─────────────────────────────────────────────────────

    async def page_cases(
        self,
        page_no: int,
        page_size: int,
        search: EvalCaseQueryParam | None = None,
        order_by: list[dict] | None = None,
    ) -> PageResultSchema[EvalCaseOutSchema]:
        offset = (page_no - 1) * page_size
        search_dict = search_to_dict(search) or {}
        keyword = search_dict.pop("keyword", None)
        if isinstance(keyword, str):
            keyword = keyword.strip() or None
        if not keyword:
            return await RagEvalCaseCRUD(self.auth, self.db).page(
                offset=offset,
                limit=page_size,
                order_by=order_by or [{"id": "desc"}],
                search=search_dict,
                out_schema=EvalCaseOutSchema,
            )

        crud = RagEvalCaseCRUD(self.auth, self.db)
        conditions = await crud._build_conditions(**search_dict)
        conditions.append(RagEvalCaseModel.question.ilike(f"%{keyword}%"))
        total = int(
            (await self.db.execute(select(func.count(RagEvalCaseModel.id)).where(*conditions))).scalar() or 0
        )
        order_exprs = crud._parse_order(order_by or [{"id": "desc"}])
        rows = (
            (
                await self.db.execute(
                    select(RagEvalCaseModel).where(*conditions).order_by(*order_exprs).offset(offset).limit(page_size)
                )
            )
            .scalars()
            .all()
        )
        return PageResultSchema(
            page_no=page_no,
            page_size=page_size,
            total=total,
            has_next=offset + page_size < total,
            items=[EvalCaseOutSchema.model_validate(r) for r in rows],
        )

    async def create_case(self, data: EvalCaseCreateSchema) -> EvalCaseOutSchema:
        payload = data.model_dump()
        payload["gold_targets"] = [g.model_dump() for g in data.gold_targets]
        obj = await RagEvalCaseCRUD(self.auth, self.db).create(data=payload)
        return EvalCaseOutSchema.model_validate(obj)

    async def update_case(self, id: int, data: EvalCaseUpdateSchema) -> EvalCaseOutSchema:
        crud = RagEvalCaseCRUD(self.auth, self.db)
        await crud.get_or_404(id=id, msg="评测用例不存在")
        payload = data.model_dump(exclude_unset=True)
        if "gold_targets" in payload and data.gold_targets is not None:
            payload["gold_targets"] = [g.model_dump() for g in data.gold_targets]
        obj = await crud.update(id=id, data=payload)
        return EvalCaseOutSchema.model_validate(obj)

    async def delete_cases(self, ids: list[int]) -> None:
        if not ids:
            raise CustomException(msg="删除失败，删除对象不能为空")
        crud = RagEvalCaseCRUD(self.auth, self.db)
        objs = await crud.get_list(search={"id": ("in", ids)})
        found = {o.id for o in objs}
        for nid in ids:
            if nid not in found:
                raise CustomException(msg="删除失败，该数据不存在")
        await crud.delete(ids=ids)

    async def import_cases(self, data: EvalCaseImportSchema) -> list[EvalCaseOutSchema]:
        if not data.cases:
            raise CustomException(msg="导入题集不能为空")
        out: list[EvalCaseOutSchema] = []
        for case in data.cases:
            out.append(await self.create_case(case))
        return out

    # ── 运行查询 ──────────────────────────────────────────────────────

    async def page_runs(
        self,
        page_no: int,
        page_size: int,
        order_by: list[dict] | None = None,
    ) -> PageResultSchema[EvalRunOutSchema]:
        offset = (page_no - 1) * page_size
        # 列表不预加载 items，避免 from_attributes 触发懒加载 MissingGreenlet
        page = await RagEvalRunCRUD(self.auth, self.db).page(
            offset=offset,
            limit=page_size,
            order_by=order_by or [{"id": "desc"}],
            search={},
        )
        items = [
            EvalRunOutSchema.model_validate(
                {c.key: getattr(row, c.key) for c in row.__table__.columns}
            )
            for row in page.items
        ]
        return PageResultSchema(
            page_no=page.page_no,
            page_size=page.page_size,
            total=page.total,
            has_next=page.has_next,
            items=items,
        )

    async def get_run(self, run_id: int) -> EvalRunOutSchema:
        result = await self.db.execute(
            select(RagEvalRunModel)
            .where(RagEvalRunModel.id == run_id, RagEvalRunModel.is_deleted.is_(False))
            .options(selectinload(RagEvalRunModel.items))
        )
        obj = result.scalar_one_or_none()
        if not obj:
            raise CustomException(msg="评测运行不存在")
        return EvalRunOutSchema.model_validate(obj)

    # ── 跑批 ──────────────────────────────────────────────────────────

    async def run_evaluation(self, req: EvalRunRequestSchema) -> EvalRunOutSchema:
        """跑批评测。

        关键：每道题的检索 / 落库各自短事务提交；生成与 Judge 的 LLM 调用一律在
        事务外执行，避免 `db_getter` 的请求级 `begin()` 跨 LLM 长时间占连接/锁。
        """
        modes: Mode = req.modes
        need_retrieval = modes in ("retrieval", "both")
        need_generation = modes in ("generation", "both")

        cases = await self._load_cases(req.case_ids)
        if not cases:
            raise CustomException(msg="没有可评测的启用用例，请先创建题集")
        if len(cases) > MAX_EVAL_CASES:
            raise CustomException(msg=f"单次跑批最多 {MAX_EVAL_CASES} 题，请缩小题集")

        if need_retrieval:
            missing_gold = [c.id for c in cases if not normalize_gold_targets(c.gold_targets)]
            if missing_gold:
                raise CustomException(
                    msg=f"检索评测要求每题至少 1 个 gold 文档，缺少标注的用例 id: {missing_gold[:10]}"
                )

        snapshots = [
            _CaseSnapshot(
                id=int(c.id),
                question=(c.question or "").strip(),
                gold_targets=c.gold_targets,
                reference_answer=c.reference_answer,
            )
            for c in cases
        ]

        if need_generation:
            from .llm import _chat_credentials

            _chat_credentials()
            if req.judge_enabled:
                from .llm import judge_credentials

                judge_credentials()

        chat_model = (settings.OPENAI_MODEL or "").strip()
        judge_model = (settings.RAG_EVAL_JUDGE_MODEL or settings.OPENAI_MODEL or "").strip()
        config_snapshot: dict[str, Any] = {
            "modes": modes,
            "top_k": req.top_k,
            "judge_enabled": req.judge_enabled,
            "chat_model": chat_model or None,
            "judge_model": judge_model or None if req.judge_enabled else None,
            "judge_prompt_version": JUDGE_PROMPT_VERSION if req.judge_enabled else None,
            "rag_min_hit_score": float(settings.RAG_MIN_HIT_SCORE),
        }
        user_id = self.auth.user.id if self.auth.user else None

        # 短事务：创建 run 行后立即提交，避免后续 LLM 期间持锁
        async with async_db_session() as db, db.begin():
            run = RagEvalRunModel(
                modes=modes,
                top_k=req.top_k,
                judge_enabled=bool(req.judge_enabled),
                case_count=len(snapshots),
                status="running",
                config_snapshot=config_snapshot,
                created_id=user_id,
                updated_id=user_id,
            )
            db.add(run)
            await db.flush()
            run_id = int(run.id)

        per_retrieval: list[tuple[bool, int | None]] = []
        judge_score_rows: list[dict[str, float | None]] = []
        fatal_error: str | None = None

        try:
            for case in snapshots:
                item_scores = await self._evaluate_one_short_tx(
                    run_id=run_id,
                    case=case,
                    top_k=req.top_k,
                    need_retrieval=need_retrieval,
                    need_generation=need_generation,
                    judge_enabled=bool(req.judge_enabled),
                    user_id=user_id,
                )
                if need_retrieval:
                    per_retrieval.append((bool(item_scores["hit"]), item_scores["rank"]))  # type: ignore[arg-type]
                if need_generation and req.judge_enabled:
                    judge_score_rows.append(
                        {
                            "faithfulness": item_scores["faithfulness"],  # type: ignore[typeddict-item]
                            "relevancy": item_scores["relevancy"],  # type: ignore[typeddict-item]
                            "correctness": item_scores["correctness"],  # type: ignore[typeddict-item]
                        }
                    )
        except CustomException as exc:
            fatal_error = (exc.msg or str(exc))[:500]
            logger.warning("RAG 评测失败 run_id={}: {}", run_id, fatal_error)
        except Exception as exc:  # noqa: BLE001
            fatal_error = str(exc)[:500]
            logger.exception("RAG 评测异常 run_id={}", run_id)

        # 短事务：汇总指标并收尾
        async with async_db_session() as db, db.begin():
            run = await db.get(RagEvalRunModel, run_id)
            if run is None:
                raise CustomException(msg="评测运行不存在")
            if fatal_error:
                run.status = "failed"
                run.error_message = fatal_error
            else:
                if need_retrieval:
                    hit_at_k, mrr = aggregate_retrieval_metrics(per_retrieval)
                    run.hit_at_k = hit_at_k
                    run.mrr = mrr
                if need_generation and req.judge_enabled:
                    run.faithfulness_avg = average_scores(judge_score_rows, "faithfulness")
                    run.relevancy_avg = average_scores(judge_score_rows, "relevancy")
                    run.correctness_avg = average_scores(judge_score_rows, "correctness")
                run.status = "completed"
                run.error_message = None
            run.updated_id = user_id

        return await self._get_run_fresh(run_id)

    async def _load_cases(self, case_ids: list[int] | None) -> list[RagEvalCaseModel]:
        # 独立短读，避免依赖请求级长事务；单测可 mock 本方法
        async with async_db_session() as db, db.begin():
            stmt = select(RagEvalCaseModel).where(
                RagEvalCaseModel.is_deleted.is_(False),
                RagEvalCaseModel.enabled.is_(True),
            )
            if case_ids:
                stmt = stmt.where(RagEvalCaseModel.id.in_(case_ids))
            stmt = stmt.order_by(RagEvalCaseModel.id.asc())
            rows = list((await db.execute(stmt)).scalars().all())
            # 脱离会话：拷贝字段到新对象，避免 expire
            out: list[RagEvalCaseModel] = []
            for r in rows:
                snap = RagEvalCaseModel(
                    question=r.question,
                    gold_targets=r.gold_targets,
                    reference_answer=r.reference_answer,
                    enabled=r.enabled,
                    remark=r.remark,
                )
                snap.id = r.id
                out.append(snap)
            return out

    async def _get_run_fresh(self, run_id: int) -> EvalRunOutSchema:
        async with async_db_session() as db, db.begin():
            result = await db.execute(
                select(RagEvalRunModel)
                .where(RagEvalRunModel.id == run_id, RagEvalRunModel.is_deleted.is_(False))
                .options(selectinload(RagEvalRunModel.items))
            )
            obj = result.scalar_one_or_none()
            if not obj:
                raise CustomException(msg="评测运行不存在")
            return EvalRunOutSchema.model_validate(obj)

    async def _evaluate_one_short_tx(
        self,
        *,
        run_id: int,
        case: _CaseSnapshot,
        top_k: int,
        need_retrieval: bool,
        need_generation: bool,
        judge_enabled: bool,
        user_id: int | None,
    ) -> dict[str, Any]:
        question = case.question
        gold = normalize_gold_targets(case.gold_targets)
        hits: list[RagSearchHitSchema] = []

        # 只读会话检索：不用 begin()，避免 embed HTTP 落在显式未提交事务内。
        # （向量检索先 embed 再查库；无 begin 时事务在首次 SQL 才 autobegin。）
        if need_retrieval or need_generation:
            async with async_db_session() as db:
                doc_svc = RagDocumentService(self.auth, db)
                hits = await doc_svc.search(query=question, top_k=top_k)

        retrieved_summary = [
            {
                "document_id": h.document_id,
                "chunk_index": h.chunk_index,
                "title": h.title,
                "score": round(float(h.score), 4),
                "content": (h.content or "")[:240],
            }
            for h in hits
        ]

        hit: bool | None = None
        rank: int | None = None
        if need_retrieval:
            hit, rank = match_hit(retrieved_summary, gold)

        generated_answer: str | None = None
        context_summary: str | None = None
        faithfulness: float | None = None
        relevancy: float | None = None
        correctness: float | None = None
        judge_error: str | None = None

        # LLM 全程在事务外
        if need_generation:
            sources, grounded = build_grounded_context(
                hits,
                question,
                min_score=float(settings.RAG_MIN_HIT_SCORE),
                max_chunks=int(settings.RAG_CONTEXT_MAX_CHUNKS),
                max_chars=int(settings.RAG_CONTEXT_MAX_CHARS),
                max_docs=int(settings.RAG_CONTEXT_MAX_DOCS),
                score_gap=float(settings.RAG_HIT_SCORE_GAP),
                score_ratio=float(settings.RAG_HIT_SCORE_RATIO),
            )
            context_summary = _summarize_context(hits, sources)
            prompt = grounded or (
                "知识库未检索到足够相关资料。请基于常识谨慎回答，并说明资料不足。\n\n"
                f"【用户问题】\n{question}"
            )
            generated_answer = await generate_answer(prompt)

            if judge_enabled:
                try:
                    raw = await judge_scores(
                        build_judge_prompt(
                            question=question,
                            context=context_summary or "",
                            answer=generated_answer or "",
                            reference=case.reference_answer,
                        )
                    )
                    scores = parse_judge_response(raw)
                    faithfulness = scores.get("faithfulness")
                    relevancy = scores.get("relevancy")
                    correctness = scores.get("correctness")
                    if faithfulness is None and relevancy is None and correctness is None:
                        judge_error = "Judge 返回无法解析的分数"
                except CustomException as exc:
                    judge_error = (exc.msg or str(exc))[:500]
                except Exception as exc:  # noqa: BLE001
                    judge_error = str(exc)[:500]

        # 短事务：落库单题结果
        async with async_db_session() as db, db.begin():
            item = RagEvalRunItemModel(
                run_id=run_id,
                case_id=case.id,
                question=question,
                hit=hit,
                rank=rank,
                retrieved=retrieved_summary if (need_retrieval or need_generation) else None,
                generated_answer=generated_answer,
                context_summary=context_summary,
                reference_answer=case.reference_answer,
                faithfulness=faithfulness,
                relevancy=relevancy,
                correctness=correctness,
                judge_error=judge_error,
                created_id=user_id,
                updated_id=user_id,
            )
            db.add(item)
            await db.flush()

        return {
            "hit": hit,
            "rank": rank,
            "faithfulness": faithfulness,
            "relevancy": relevancy,
            "correctness": correctness,
        }


def _summarize_context(hits: list[RagSearchHitSchema], sources: list[dict[str, Any]]) -> str:
    if sources:
        parts = []
        for s in sources:
            chunks = ",".join(str(i) for i in (s.get("chunk_indices") or []))
            parts.append(f"doc={s.get('document_id')}《{s.get('title')}》chunks=[{chunks}]")
        return "; ".join(parts)[:1000]
    if not hits:
        return "（无检索命中）"
    return "; ".join(
        f"doc={h.document_id}#{h.chunk_index} score={h.score:.3f}" for h in hits[:5]
    )[:1000]
