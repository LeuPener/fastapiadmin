"""seed RAG evaluation menu + buttons

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-12-02 12:20:00.000000

存量库不会重跑 sys_menu.json 种子，故用迁移幂等写入「RAG 评测」菜单与按钮，
并把权限挂到已有 module_rag:document:query 的角色上。
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
import sqlalchemy as sa
from alembic import context, op

revision: str = "e5f6a7b8c9d0"
down_revision: str | None = "d4e5f6a7b8c9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PAGE_UUID = "rag-menu-evaluation"
BUTTONS = [
    ("rag-menu-evaluation-query", "查询", "module_rag:evaluation:query", 1, "查询评测题集与运行"),
    ("rag-menu-evaluation-create", "创建", "module_rag:evaluation:create", 2, "创建/编辑评测用例"),
    ("rag-menu-evaluation-execute", "执行", "module_rag:evaluation:execute", 3, "执行评测跑批"),
    ("rag-menu-evaluation-delete", "删除", "module_rag:evaluation:delete", 4, "删除评测用例"),
]


def _now() -> datetime:
    return datetime.now(UTC)


def upgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    role_menu = sa.Table("sys_role_menus", metadata, autoload_with=bind)

    rag_id = bind.execute(
        sa.select(menu.c.id).where(menu.c.route_name == "Rag").limit(1)
    ).scalar_one_or_none()
    if rag_id is None:
        return

    page_id = bind.execute(
        sa.select(menu.c.id).where(menu.c.uuid == PAGE_UUID).limit(1)
    ).scalar_one_or_none()
    if page_id is None:
        result = bind.execute(
            menu.insert().values(
                uuid=PAGE_UUID,
                name="RAG 评测",
                type=2,
                order=2,
                permission="module_rag:evaluation:query",
                icon="ri:flask-line",
                route_name="RagEvaluation",
                route_path="evaluation",
                component_path="module_rag/evaluation/index",
                redirect=None,
                hidden=False,
                keep_alive=True,
                always_show=False,
                title="RAG 评测",
                params=None,
                affix=False,
                link=None,
                is_iframe=False,
                is_hide_tab=False,
                active_path=None,
                show_badge=False,
                show_text_badge=None,
                scope="web",
                status=0,
                description="检索与生成评测",
                parent_id=rag_id,
                is_deleted=False,
                created_time=_now(),
                updated_time=_now(),
            )
        )
        page_id = result.inserted_primary_key[0]

    button_ids: list[int] = [page_id]
    for uuid, name, permission, order, description in BUTTONS:
        existing = bind.execute(
            sa.select(menu.c.id).where(menu.c.uuid == uuid).limit(1)
        ).scalar_one_or_none()
        if existing:
            button_ids.append(existing)
            continue
        result = bind.execute(
            menu.insert().values(
                uuid=uuid,
                name=name,
                type=3,
                order=order,
                permission=permission,
                icon=None,
                route_name=None,
                route_path=None,
                component_path=None,
                redirect=None,
                hidden=False,
                keep_alive=True,
                always_show=False,
                title=name,
                params=None,
                affix=False,
                link=None,
                is_iframe=False,
                is_hide_tab=False,
                active_path=None,
                show_badge=False,
                show_text_badge=None,
                scope="web",
                status=0,
                description=description,
                parent_id=page_id,
                is_deleted=False,
                created_time=_now(),
                updated_time=_now(),
            )
        )
        button_ids.append(result.inserted_primary_key[0])

    # 跟随已有文档查询权限的角色，避免超管以外完全看不到
    doc_menu_id = bind.execute(
        sa.select(menu.c.id)
        .where(menu.c.permission == "module_rag:document:query", menu.c.type == 2)
        .limit(1)
    ).scalar_one_or_none()
    role_ids: set[int] = set()
    if doc_menu_id:
        role_ids = {
            row.role_id
            for row in bind.execute(
                sa.select(role_menu.c.role_id).where(role_menu.c.menu_id == doc_menu_id)
            ).all()
        }
    for menu_id in button_ids:
        for role_id in role_ids:
            exists = bind.execute(
                sa.select(role_menu.c.role_id)
                .where(role_menu.c.role_id == role_id, role_menu.c.menu_id == menu_id)
                .limit(1)
            ).first()
            if not exists:
                bind.execute(role_menu.insert().values(role_id=role_id, menu_id=menu_id))


def downgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    role_menu = sa.Table("sys_role_menus", metadata, autoload_with=bind)
    uuids = [PAGE_UUID, *[b[0] for b in BUTTONS]]
    menu_ids = [
        row.id
        for row in bind.execute(sa.select(menu.c.id).where(menu.c.uuid.in_(uuids))).all()
    ]
    if menu_ids:
        bind.execute(role_menu.delete().where(role_menu.c.menu_id.in_(menu_ids)))
        bind.execute(menu.delete().where(menu.c.id.in_(menu_ids)))
