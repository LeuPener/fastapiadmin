from typing import Annotated

from fastapi import APIRouter, Body, Depends, Path, Query, Security, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import ResponseSchema, SuccessResponse
from app.core.base_schema import AuthSchema, PageResultSchema, PaginationQueryParam
from app.core.dependencies import AuthPermission, db_getter
from app.core.router_class import OperationLogRoute

from .schema import (
    EvalCaseCreateSchema,
    EvalCaseImportSchema,
    EvalCaseOutSchema,
    EvalCaseQueryParam,
    EvalCaseUpdateSchema,
    EvalRunOutSchema,
    EvalRunRequestSchema,
)
from .service import RagEvalService

EvaluationRouter = APIRouter(route_class=OperationLogRoute, prefix="/evaluation", tags=["RAG评测"])


@EvaluationRouter.get(
    "/case/list",
    summary="分页查询评测题集",
    response_model=ResponseSchema[PageResultSchema[EvalCaseOutSchema]],
)
async def list_eval_case_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_rag:evaluation:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    page: Annotated[PaginationQueryParam, Depends()],
    search: Annotated[EvalCaseQueryParam, Query()],
) -> JSONResponse:
    result = await RagEvalService(auth, db).page_cases(
        page_no=page.page_no,
        page_size=page.page_size,
        search=search,
        order_by=page.order_by,
    )
    return SuccessResponse(data=result, msg="查询评测题集成功")


@EvaluationRouter.post(
    "/case/create",
    status_code=status.HTTP_201_CREATED,
    summary="创建评测用例",
    response_model=ResponseSchema[EvalCaseOutSchema],
)
async def create_eval_case_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_rag:evaluation:create"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    data: Annotated[EvalCaseCreateSchema, Body()],
) -> JSONResponse:
    result = await RagEvalService(auth, db).create_case(data)
    return SuccessResponse(data=result, msg="创建评测用例成功")


@EvaluationRouter.put(
    "/case/update/{id}",
    summary="更新评测用例",
    response_model=ResponseSchema[EvalCaseOutSchema],
)
async def update_eval_case_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_rag:evaluation:create"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(gt=0)],
    data: Annotated[EvalCaseUpdateSchema, Body()],
) -> JSONResponse:
    result = await RagEvalService(auth, db).update_case(id, data)
    return SuccessResponse(data=result, msg="更新评测用例成功")


@EvaluationRouter.delete(
    "/case/delete",
    summary="删除评测用例",
    response_model=ResponseSchema[None],
)
async def delete_eval_case_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_rag:evaluation:delete"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    ids: Annotated[list[int], Body(description="ID列表")],
) -> JSONResponse:
    await RagEvalService(auth, db).delete_cases(ids)
    return SuccessResponse(msg="删除评测用例成功")


@EvaluationRouter.post(
    "/case/import",
    status_code=status.HTTP_201_CREATED,
    summary="批量导入评测题集",
    response_model=ResponseSchema[list[EvalCaseOutSchema]],
)
async def import_eval_case_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_rag:evaluation:create"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    data: Annotated[EvalCaseImportSchema, Body()],
) -> JSONResponse:
    result = await RagEvalService(auth, db).import_cases(data)
    return SuccessResponse(data=result, msg="导入评测题集成功")


@EvaluationRouter.post(
    "/run",
    summary="执行评测跑批",
    response_model=ResponseSchema[EvalRunOutSchema],
)
async def run_eval_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_rag:evaluation:execute"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    data: Annotated[EvalRunRequestSchema, Body()],
) -> JSONResponse:
    result = await RagEvalService(auth, db).run_evaluation(data)
    return SuccessResponse(data=result, msg="评测跑批完成" if result.status == "completed" else "评测跑批结束")


@EvaluationRouter.get(
    "/run/list",
    summary="分页查询评测运行",
    response_model=ResponseSchema[PageResultSchema[EvalRunOutSchema]],
)
async def list_eval_run_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_rag:evaluation:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    page: Annotated[PaginationQueryParam, Depends()],
) -> JSONResponse:
    result = await RagEvalService(auth, db).page_runs(
        page_no=page.page_no,
        page_size=page.page_size,
        order_by=page.order_by,
    )
    return SuccessResponse(data=result, msg="查询评测运行成功")


@EvaluationRouter.get(
    "/run/detail/{id}",
    summary="评测运行详情",
    response_model=ResponseSchema[EvalRunOutSchema],
)
async def detail_eval_run_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_rag:evaluation:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(gt=0)],
) -> JSONResponse:
    result = await RagEvalService(auth, db).get_run(id)
    return SuccessResponse(data=result, msg="查询评测运行详情成功")
