from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.base_crud import CRUDBase
from app.core.base_schema import AuthSchema

from .model import RagEvalCaseModel, RagEvalRunItemModel, RagEvalRunModel
from .schema import EvalCaseCreateSchema, EvalCaseUpdateSchema


class _RunPlaceholder(BaseModel):
    """运行表不走通用 create/update schema，仅占位满足 CRUDBase 泛型。"""


class RagEvalCaseCRUD(CRUDBase[RagEvalCaseModel, EvalCaseCreateSchema, EvalCaseUpdateSchema]):
    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        super().__init__(model=RagEvalCaseModel, auth=auth, db=db)


class RagEvalRunCRUD(CRUDBase[RagEvalRunModel, _RunPlaceholder, _RunPlaceholder]):
    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        super().__init__(model=RagEvalRunModel, auth=auth, db=db)


class RagEvalRunItemCRUD(CRUDBase[RagEvalRunItemModel, _RunPlaceholder, _RunPlaceholder]):
    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        super().__init__(model=RagEvalRunItemModel, auth=auth, db=db)
