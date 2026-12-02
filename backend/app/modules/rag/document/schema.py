from pydantic import BaseModel, ConfigDict, Field

from app.core.base_schema import BaseQueryParam, BaseSchema, UserByQueryParam, UserBySchema


class RagDocumentCreateSchema(BaseModel):
    """内部创建用（上传落库）。"""

    title: str = Field(..., min_length=1, max_length=200, description="文档标题")
    filename: str = Field(..., min_length=1, max_length=255, description="原始文件名")
    stored_name: str = Field(..., min_length=1, max_length=255, description="存储文件名")
    content_type: str | None = Field(default=None, max_length=128, description="MIME类型")
    file_size: int = Field(default=0, ge=0, description="文件大小(字节)")
    storage_path: str = Field(..., min_length=1, max_length=500, description="相对存储路径")
    file_url: str | None = Field(default=None, max_length=500, description="访问URL")
    status: int = Field(default=0, ge=0, le=3, description="状态")
    error_message: str | None = Field(default=None, max_length=500, description="错误摘要")
    description: str | None = Field(default=None, max_length=500, description="备注")
    chunk_count: int = Field(default=0, ge=0, description="分块数量")


class RagDocumentUpdateSchema(BaseModel):
    """预留更新模型。"""

    title: str | None = Field(default=None, min_length=1, max_length=200, description="文档标题")
    description: str | None = Field(default=None, max_length=500, description="备注")
    status: int | None = Field(default=None, ge=0, le=3, description="状态")
    error_message: str | None = Field(default=None, max_length=500, description="错误摘要")
    chunk_count: int | None = Field(default=None, ge=0, description="分块数量")


class RagDocumentOutSchema(RagDocumentCreateSchema, BaseSchema, UserBySchema):
    """文档响应模型。"""

    model_config = ConfigDict(from_attributes=True)


class RagDocumentContentSchema(BaseModel):
    """文档解析内容。"""

    id: int
    title: str
    filename: str
    status: int
    content: str
    error_message: str | None = None


class RagDocumentQueryParam(BaseQueryParam, UserByQueryParam):
    """文档列表查询参数。"""

    keyword: str | None = Field(None, description="关键字（匹配标题或文件名）")
    title: str | None = Field(None, description="标题", json_schema_extra={"q": "like"})
    filename: str | None = Field(None, description="原始文件名", json_schema_extra={"q": "like"})
    status: int | None = Field(None, ge=0, le=3, description="状态", json_schema_extra={"q": "eq"})


class RagSearchRequestSchema(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000, description="检索问题")
    top_k: int | None = Field(default=None, ge=1, le=20, description="返回条数")


class RagSearchHitSchema(BaseModel):
    document_id: int
    title: str
    filename: str
    chunk_index: int
    content: str
    score: float
