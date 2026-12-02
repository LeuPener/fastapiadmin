from sqlalchemy.ext.asyncio import AsyncSession

from app.core.base_crud import CRUDBase
from app.core.base_schema import AuthSchema

from .model import RagDocumentModel
from .schema import RagDocumentCreateSchema, RagDocumentUpdateSchema


class RagDocumentCRUD(CRUDBase[RagDocumentModel, RagDocumentCreateSchema, RagDocumentUpdateSchema]):
    """RAG 文档数据层。"""

    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        super().__init__(model=RagDocumentModel, auth=auth, db=db)
