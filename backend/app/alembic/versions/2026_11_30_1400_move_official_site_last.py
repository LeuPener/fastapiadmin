"""move official site menu to the end

Revision ID: e0f1a2b3c4d5
Revises: d9e0f1a2b3c4
Create Date: 2026-11-30 14:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e0f1a2b3c4d5"
down_revision: str | None = "d9e0f1a2b3c4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _set_official_site_order(order: int) -> None:
    bind = op.get_bind()
    menu = sa.Table("sys_menu", sa.MetaData(), autoload_with=bind)
    bind.execute(
        menu.update()
        .where(
            menu.c.name == "项目官网",
            menu.c.scope == "web",
            menu.c.is_deleted.is_(False),
        )
        .values({menu.c.order: order})
    )


def upgrade() -> None:
    _set_official_site_order(99)


def downgrade() -> None:
    _set_official_site_order(3)
