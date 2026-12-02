from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Security
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import ResponseSchema, SuccessResponse
from app.core.base_schema import AuthSchema, PageResultSchema, PaginationQueryParam
from app.core.dependencies import AuthPermission, db_getter
from app.core.router_class import OperationLogRoute

from .schema import (
    UsageBreakdownItemSchema,
    UsageListItemSchema,
    UsageSummarySchema,
    UsageTrendPointSchema,
)
from .service import AiUsageService

UsageRouter = APIRouter(route_class=OperationLogRoute, prefix="/usage", tags=["AI用量"])


@UsageRouter.get(
    "/summary",
    summary="Token 用量总览",
    response_model=ResponseSchema[UsageSummarySchema],
)
async def usage_summary_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_ai:usage:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
) -> JSONResponse:
    data = await AiUsageService(auth, db).summary(date_from, date_to)
    return SuccessResponse(data=data, msg="查询成功")


@UsageRouter.get(
    "/trend",
    summary="Token 用量按日趋势",
    response_model=ResponseSchema[list[UsageTrendPointSchema]],
)
async def usage_trend_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_ai:usage:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
) -> JSONResponse:
    data = await AiUsageService(auth, db).trend(date_from, date_to)
    return SuccessResponse(data=data, msg="查询成功")


@UsageRouter.get(
    "/breakdown",
    summary="Token 用量拆分",
    response_model=ResponseSchema[list[UsageBreakdownItemSchema]],
)
async def usage_breakdown_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_ai:usage:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    by: Literal["model", "user"] = Query(default="model"),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
) -> JSONResponse:
    data = await AiUsageService(auth, db).breakdown(by, date_from, date_to)
    return SuccessResponse(data=data, msg="查询成功")


@UsageRouter.get(
    "/list",
    summary="Token 用量明细",
    response_model=ResponseSchema[PageResultSchema[UsageListItemSchema]],
)
async def usage_list_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_ai:usage:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    page: Annotated[PaginationQueryParam, Depends()],
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
) -> JSONResponse:
    data = await AiUsageService(auth, db).page(
        page_no=page.page_no,
        page_size=page.page_size,
        date_from=date_from,
        date_to=date_to,
    )
    return SuccessResponse(data=data, msg="查询成功")
