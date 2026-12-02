from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Body, Depends, File, Form, Path, Query, Request, Security, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import ResponseSchema, SuccessResponse
from app.core.base_schema import AuthSchema, PageResultSchema, PaginationQueryParam
from app.core.dependencies import AuthPermission, db_getter
from app.core.router_class import OperationLogRoute

from .schema import (
    RagDocumentContentSchema,
    RagDocumentOutSchema,
    RagDocumentQueryParam,
    RagSearchHitSchema,
    RagSearchRequestSchema,
)
from .service import RagDocumentService

DocumentRouter = APIRouter(route_class=OperationLogRoute, prefix="/document", tags=["RAG文档管理"])


@DocumentRouter.get(
    "/list",
    summary="查询知识库源文件列表",
    response_model=ResponseSchema[PageResultSchema[RagDocumentOutSchema]],
)
async def list_document_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_rag:document:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    page: Annotated[PaginationQueryParam, Depends()],
    search: Annotated[RagDocumentQueryParam, Query()],
) -> JSONResponse:
    result = await RagDocumentService(auth, db).page(
        page_no=page.page_no,
        page_size=page.page_size,
        search=search,
        order_by=page.order_by,
    )
    return SuccessResponse(data=result, msg="查询文档列表成功")


@DocumentRouter.get(
    "/content/{id}",
    summary="查看文档解析内容",
    response_model=ResponseSchema[RagDocumentContentSchema],
)
async def content_document_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_rag:document:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(description="文档ID", gt=0)],
) -> JSONResponse:
    result = await RagDocumentService(auth, db).get_content(document_id=id)
    return SuccessResponse(data=result, msg="查询文档内容成功")


@DocumentRouter.post(
    "/upload",
    status_code=status.HTTP_201_CREATED,
    summary="上传知识库源文件",
    response_model=ResponseSchema[RagDocumentOutSchema],
)
async def upload_document_controller(
    request: Request,
    background_tasks: BackgroundTasks,
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_rag:document:create"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    file: Annotated[UploadFile, File(description="源文件")],
    title: Annotated[str | None, Form(description="文档标题，默认取文件名")] = None,
) -> JSONResponse:
    result = await RagDocumentService(auth, db).upload(
        base_url=str(request.base_url),
        file=file,
        title=title,
        background_tasks=background_tasks,
    )
    return SuccessResponse(data=result, msg="上传文档成功")


@DocumentRouter.post(
    "/reindex/{id}",
    summary="重试文档索引",
    response_model=ResponseSchema[RagDocumentOutSchema],
)
async def reindex_document_controller(
    background_tasks: BackgroundTasks,
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_rag:document:reindex"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(description="文档ID", gt=0)],
) -> JSONResponse:
    result = await RagDocumentService(auth, db).reindex(document_id=id, background_tasks=background_tasks)
    return SuccessResponse(data=result, msg="已提交重新索引")


@DocumentRouter.post(
    "/search",
    summary="知识库语义检索",
    response_model=ResponseSchema[list[RagSearchHitSchema]],
)
async def search_document_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_rag:document:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    body: RagSearchRequestSchema,
) -> JSONResponse:
    result = await RagDocumentService(auth, db).search(query=body.query, top_k=body.top_k)
    return SuccessResponse(data=result, msg="检索成功")


@DocumentRouter.delete(
    "/delete",
    summary="删除知识库源文件",
    response_model=ResponseSchema[None],
)
async def delete_document_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_rag:document:delete"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    ids: Annotated[list[int], Body(description="ID列表")],
) -> JSONResponse:
    await RagDocumentService(auth, db).delete(ids=ids)
    return SuccessResponse(msg="删除文档成功")
