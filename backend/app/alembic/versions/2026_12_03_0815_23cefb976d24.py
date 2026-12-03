"""merge_rag_eval_and_user_social

Revision ID: 23cefb976d24
Revises: e5f6a7b8c9d0, f1a2b3c4d5e6
Create Date: 2026-12-03 08:15:51.123805

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '23cefb976d24'
down_revision: Union[str, None] = ('e5f6a7b8c9d0', 'f1a2b3c4d5e6')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
