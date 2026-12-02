from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.setting import settings
from app.core.base_schema import AuthSchema, PageResultSchema
from app.core.exceptions import CustomException

from .model import AiTokenUsageModel
from .pricing import estimate_cost, parse_price_table
from .schema import (
    UsageBreakdownItemSchema,
    UsageListItemSchema,
    UsageSummarySchema,
    UsageTrendPointSchema,
)


def _day_bounds(date_from: date | None, date_to: date | None) -> tuple[datetime, datetime]:
    today = datetime.now(timezone.utc).date()
    start_d = date_from or (today - timedelta(days=6))
    end_d = date_to or today
    if end_d < start_d:
        start_d, end_d = end_d, start_d
    start = datetime.combine(start_d, time.min, tzinfo=timezone.utc)
    end = datetime.combine(end_d + timedelta(days=1), time.min, tzinfo=timezone.utc)
    return start, end


class AiUsageService:
    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        self.auth = auth
        self.db = db
        self.prices = parse_price_table(settings.AI_TOKEN_PRICE_JSON)

    def _base_filters(self, start: datetime, end: datetime) -> list[Any]:
        conds: list[Any] = [
            AiTokenUsageModel.is_deleted.is_(False),
            AiTokenUsageModel.created_time >= start,
            AiTokenUsageModel.created_time < end,
        ]
        user = self.auth.user
        # 设计默认：具备 usage:query 的角色看全局；此处权限已在路由校验。
        # 非超管且无通配时仍看全局（权限即授权范围）。
        _ = user
        return conds

    async def summary(self, date_from: date | None, date_to: date | None) -> UsageSummarySchema:
        start, end = _day_bounds(date_from, date_to)
        conds = self._base_filters(start, end)
        row = (
            await self.db.execute(
                select(
                    func.count(AiTokenUsageModel.id),
                    func.coalesce(func.sum(AiTokenUsageModel.total_tokens), 0),
                    func.coalesce(func.sum(AiTokenUsageModel.prompt_tokens), 0),
                    func.coalesce(func.sum(AiTokenUsageModel.completion_tokens), 0),
                ).where(*conds)
            )
        ).one()
        call_count = int(row[0] or 0)
        total_tokens = int(row[1] or 0)
        prompt_tokens = int(row[2] or 0)
        completion_tokens = int(row[3] or 0)

        scene_rows = (
            await self.db.execute(
                select(
                    AiTokenUsageModel.scene,
                    func.coalesce(func.sum(AiTokenUsageModel.total_tokens), 0),
                )
                .where(*conds)
                .group_by(AiTokenUsageModel.scene)
            )
        ).all()
        chat_tokens = 0
        embedding_tokens = 0
        for scene, tokens in scene_rows:
            if scene == "chat":
                chat_tokens = int(tokens or 0)
            elif scene == "embedding":
                embedding_tokens = int(tokens or 0)

        cost, currency, available = await self._sum_cost(conds)
        hint = None if available else "未配置模型单价（AI_TOKEN_PRICE_JSON），费用暂不可用"
        return UsageSummarySchema(
            call_count=call_count,
            total_tokens=total_tokens,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            estimated_cost=cost,
            currency=currency,
            cost_available=available,
            chat_tokens=chat_tokens,
            embedding_tokens=embedding_tokens,
            cost_hint=hint,
        )

    async def trend(self, date_from: date | None, date_to: date | None) -> list[UsageTrendPointSchema]:
        start, end = _day_bounds(date_from, date_to)
        conds = self._base_filters(start, end)
        day_col = func.date(AiTokenUsageModel.created_time)
        rows = (
            await self.db.execute(
                select(
                    day_col.label("day"),
                    func.count(AiTokenUsageModel.id),
                    func.coalesce(func.sum(AiTokenUsageModel.total_tokens), 0),
                    func.coalesce(func.sum(AiTokenUsageModel.prompt_tokens), 0),
                    func.coalesce(func.sum(AiTokenUsageModel.completion_tokens), 0),
                    AiTokenUsageModel.model,
                )
                .where(*conds)
                .group_by(day_col, AiTokenUsageModel.model)
                .order_by(day_col)
            )
        ).all()

        buckets: dict[date, dict[str, Any]] = {}
        for day, count, tokens, prompt, completion, model in rows:
            d = day if isinstance(day, date) else date.fromisoformat(str(day))
            bucket = buckets.setdefault(
                d, {"call_count": 0, "total_tokens": 0, "cost": 0.0, "cost_ok": False}
            )
            bucket["call_count"] += int(count or 0)
            bucket["total_tokens"] += int(tokens or 0)
            c, _, ok = estimate_cost(
                model=str(model),
                prompt_tokens=int(prompt or 0),
                completion_tokens=int(completion or 0),
                price_table=self.prices,
            )
            if ok and c is not None:
                bucket["cost"] += c
                bucket["cost_ok"] = True

        # 补齐空日
        cur = start.date()
        end_d = (end - timedelta(seconds=1)).date()
        out: list[UsageTrendPointSchema] = []
        while cur <= end_d:
            b = buckets.get(cur)
            if b:
                out.append(
                    UsageTrendPointSchema(
                        day=cur,
                        call_count=b["call_count"],
                        total_tokens=b["total_tokens"],
                        estimated_cost=b["cost"] if b["cost_ok"] else None,
                    )
                )
            else:
                out.append(UsageTrendPointSchema(day=cur))
            cur += timedelta(days=1)
        return out

    async def breakdown(
        self, by: str, date_from: date | None, date_to: date | None
    ) -> list[UsageBreakdownItemSchema]:
        if by not in {"model", "user"}:
            raise CustomException(msg="by 仅支持 model 或 user")
        start, end = _day_bounds(date_from, date_to)
        conds = self._base_filters(start, end)
        if by == "user":
            rows = (
                await self.db.execute(
                    select(
                        AiTokenUsageModel.user_id,
                        func.max(AiTokenUsageModel.username),
                        func.count(AiTokenUsageModel.id),
                        func.coalesce(func.sum(AiTokenUsageModel.total_tokens), 0),
                        func.coalesce(func.sum(AiTokenUsageModel.prompt_tokens), 0),
                        func.coalesce(func.sum(AiTokenUsageModel.completion_tokens), 0),
                    )
                    .where(*conds)
                    .group_by(AiTokenUsageModel.user_id)
                    .order_by(func.sum(AiTokenUsageModel.total_tokens).desc())
                    .limit(50)
                )
            ).all()
            items: list[UsageBreakdownItemSchema] = []
            for uid, uname, count, tokens, prompt, completion in rows:
                cost, _, ok = estimate_cost(
                    model="*",
                    prompt_tokens=int(prompt or 0),
                    completion_tokens=int(completion or 0),
                    price_table=self.prices,
                )
                items.append(
                    UsageBreakdownItemSchema(
                        key=str(uid if uid is not None else "unknown"),
                        label=str(uname or (f"用户#{uid}" if uid is not None else "未知用户")),
                        call_count=int(count or 0),
                        total_tokens=int(tokens or 0),
                        estimated_cost=cost if ok else None,
                    )
                )
            return items

        rows = (
            await self.db.execute(
                select(
                    AiTokenUsageModel.model,
                    func.count(AiTokenUsageModel.id),
                    func.coalesce(func.sum(AiTokenUsageModel.total_tokens), 0),
                    func.coalesce(func.sum(AiTokenUsageModel.prompt_tokens), 0),
                    func.coalesce(func.sum(AiTokenUsageModel.completion_tokens), 0),
                )
                .where(*conds)
                .group_by(AiTokenUsageModel.model)
                .order_by(func.sum(AiTokenUsageModel.total_tokens).desc())
                .limit(50)
            )
        ).all()
        items = []
        for model, count, tokens, prompt, completion in rows:
            cost, _, ok = estimate_cost(
                model=str(model),
                prompt_tokens=int(prompt or 0),
                completion_tokens=int(completion or 0),
                price_table=self.prices,
            )
            items.append(
                UsageBreakdownItemSchema(
                    key=str(model),
                    label=str(model),
                    call_count=int(count or 0),
                    total_tokens=int(tokens or 0),
                    estimated_cost=cost if ok else None,
                )
            )
        return items

    async def page(
        self,
        page_no: int,
        page_size: int,
        date_from: date | None,
        date_to: date | None,
    ) -> PageResultSchema[UsageListItemSchema]:
        start, end = _day_bounds(date_from, date_to)
        conds = self._base_filters(start, end)
        total = int(
            (
                await self.db.execute(select(func.count(AiTokenUsageModel.id)).where(*conds))
            ).scalar_one()
            or 0
        )
        rows = (
            (
                await self.db.execute(
                    select(AiTokenUsageModel)
                    .where(*conds)
                    .order_by(AiTokenUsageModel.created_time.desc())
                    .offset((page_no - 1) * page_size)
                    .limit(page_size)
                )
            )
            .scalars()
            .all()
        )
        items: list[UsageListItemSchema] = []
        for r in rows:
            cost, _, ok = estimate_cost(
                model=r.model,
                prompt_tokens=r.prompt_tokens,
                completion_tokens=r.completion_tokens,
                price_table=self.prices,
            )
            items.append(
                UsageListItemSchema(
                    id=r.id,
                    user_id=r.user_id,
                    username=r.username,
                    model=r.model,
                    scene=r.scene,
                    prompt_tokens=r.prompt_tokens,
                    completion_tokens=r.completion_tokens,
                    total_tokens=r.total_tokens,
                    estimated=r.estimated,
                    estimated_cost=cost if ok else None,
                    created_time=r.created_time,
                )
            )
        return PageResultSchema[UsageListItemSchema](
            page_no=page_no, page_size=page_size, total=total, items=items, has_next=page_no * page_size < total
        )

    async def _sum_cost(self, conds: list[Any]) -> tuple[float | None, str | None, bool]:
        rows = (
            await self.db.execute(
                select(
                    AiTokenUsageModel.model,
                    func.coalesce(func.sum(AiTokenUsageModel.prompt_tokens), 0),
                    func.coalesce(func.sum(AiTokenUsageModel.completion_tokens), 0),
                )
                .where(*conds)
                .group_by(AiTokenUsageModel.model)
            )
        ).all()
        if not rows:
            return 0.0 if self.prices else None, ("CNY" if self.prices else None), bool(self.prices)

        total = 0.0
        currency: str | None = None
        any_ok = False
        all_ok = True
        for model, prompt, completion in rows:
            c, cur, ok = estimate_cost(
                model=str(model),
                prompt_tokens=int(prompt or 0),
                completion_tokens=int(completion or 0),
                price_table=self.prices,
            )
            if ok and c is not None:
                total += c
                any_ok = True
                currency = cur or currency or "CNY"
            else:
                all_ok = False
        if not any_ok:
            return None, None, False
        # 部分模型缺单价：仍返回已算部分，但 cost_available=False 提示不全？规格：缺配置标不可用。
        # 采用：全部可算才 available；否则 available=False 但仍给 partial cost
        return total, currency, all_ok
