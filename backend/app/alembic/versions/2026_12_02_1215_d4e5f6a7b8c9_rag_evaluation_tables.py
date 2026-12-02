"""rag evaluation case/run/item tables

Revision ID: d4e5f6a7b8c9
Revises: 2c77f4eeb419
Create Date: 2026-12-02 12:15:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.base_model import JSONType

# revision identifiers, used by Alembic.
revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, None] = "2c77f4eeb419"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _mixin_columns() -> list[sa.Column]:
    return [
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("uuid", sa.String(length=64), nullable=False, comment="UUID全局唯一标识"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, comment="是否已删除(0:未删除 1:已删除)"),
        sa.Column("created_time", sa.DateTime(timezone=True), nullable=False, comment="创建时间"),
        sa.Column("updated_time", sa.DateTime(timezone=True), nullable=False, comment="更新时间"),
        sa.Column("deleted_time", sa.DateTime(timezone=True), nullable=True, comment="删除时间"),
        sa.Column("created_id", sa.Integer(), nullable=True, comment="创建人ID"),
        sa.Column("updated_id", sa.Integer(), nullable=True, comment="更新人ID"),
        sa.Column("deleted_id", sa.Integer(), nullable=True, comment="删除人ID"),
    ]


def _mixin_indexes(batch_op, table: str) -> None:
    batch_op.create_index(batch_op.f(f"ix_{table}_created_time"), ["created_time"], unique=False)
    batch_op.create_index(batch_op.f(f"ix_{table}_created_id"), ["created_id"], unique=False)
    batch_op.create_index(batch_op.f(f"ix_{table}_updated_id"), ["updated_id"], unique=False)
    batch_op.create_index(batch_op.f(f"ix_{table}_deleted_id"), ["deleted_id"], unique=False)
    batch_op.create_index(batch_op.f(f"ix_{table}_id"), ["id"], unique=False)
    batch_op.create_index(batch_op.f(f"ix_{table}_is_deleted"), ["is_deleted"], unique=False)
    batch_op.create_index(batch_op.f(f"ix_{table}_uuid"), ["uuid"], unique=True)


def upgrade() -> None:
    op.create_table(
        "rag_eval_case",
        sa.Column("question", sa.Text(), nullable=False, comment="评测问题"),
        sa.Column("gold_targets", JSONType, nullable=True, comment="gold命中目标[{document_id,chunk_index?}]"),
        sa.Column("reference_answer", sa.Text(), nullable=True, comment="参考答案"),
        sa.Column("enabled", sa.Boolean(), nullable=False, comment="是否启用"),
        sa.Column("remark", sa.String(length=500), nullable=True, comment="备注"),
        *_mixin_columns(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rag_eval_case")),
        comment="RAG评测题集",
    )
    with op.batch_alter_table("rag_eval_case", schema=None) as batch_op:
        _mixin_indexes(batch_op, "rag_eval_case")

    op.create_table(
        "rag_eval_run",
        sa.Column("modes", sa.String(length=32), nullable=False, comment="retrieval|generation|both"),
        sa.Column("top_k", sa.Integer(), nullable=False, comment="检索TopK"),
        sa.Column("judge_enabled", sa.Boolean(), nullable=False, comment="是否启用Judge"),
        sa.Column("case_count", sa.Integer(), nullable=False, comment="用例数"),
        sa.Column("hit_at_k", sa.Float(), nullable=True, comment="Hit@K"),
        sa.Column("mrr", sa.Float(), nullable=True, comment="MRR"),
        sa.Column("faithfulness_avg", sa.Float(), nullable=True, comment="Faithfulness均值"),
        sa.Column("relevancy_avg", sa.Float(), nullable=True, comment="Relevancy均值"),
        sa.Column("correctness_avg", sa.Float(), nullable=True, comment="Correctness均值"),
        sa.Column("status", sa.String(length=32), nullable=False, comment="pending|running|completed|failed"),
        sa.Column("error_message", sa.String(length=500), nullable=True, comment="错误摘要"),
        sa.Column("config_snapshot", JSONType, nullable=True, comment="配置快照"),
        *_mixin_columns(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rag_eval_run")),
        comment="RAG评测运行",
    )
    with op.batch_alter_table("rag_eval_run", schema=None) as batch_op:
        _mixin_indexes(batch_op, "rag_eval_run")

    op.create_table(
        "rag_eval_run_item",
        sa.Column("run_id", sa.Integer(), nullable=False, comment="运行ID"),
        sa.Column("case_id", sa.Integer(), nullable=True, comment="用例ID"),
        sa.Column("question", sa.Text(), nullable=False, comment="问题快照"),
        sa.Column("hit", sa.Boolean(), nullable=True, comment="是否命中"),
        sa.Column("rank", sa.Integer(), nullable=True, comment="首次命中排名"),
        sa.Column("retrieved", JSONType, nullable=True, comment="Top-K摘要"),
        sa.Column("generated_answer", sa.Text(), nullable=True, comment="生成答案"),
        sa.Column("context_summary", sa.Text(), nullable=True, comment="上下文摘要"),
        sa.Column("reference_answer", sa.Text(), nullable=True, comment="参考答案快照"),
        sa.Column("faithfulness", sa.Float(), nullable=True, comment="Faithfulness"),
        sa.Column("relevancy", sa.Float(), nullable=True, comment="Answer Relevancy"),
        sa.Column("correctness", sa.Float(), nullable=True, comment="Correctness"),
        sa.Column("judge_error", sa.String(length=500), nullable=True, comment="Judge错误"),
        *_mixin_columns(),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["rag_eval_run.id"],
            name=op.f("fk_rag_eval_run_item_run_id_rag_eval_run"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rag_eval_run_item")),
        comment="RAG评测运行明细",
    )
    with op.batch_alter_table("rag_eval_run_item", schema=None) as batch_op:
        _mixin_indexes(batch_op, "rag_eval_run_item")
        batch_op.create_index(batch_op.f("ix_rag_eval_run_item_run_id"), ["run_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_rag_eval_run_item_case_id"), ["case_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("rag_eval_run_item", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_rag_eval_run_item_case_id"))
        batch_op.drop_index(batch_op.f("ix_rag_eval_run_item_run_id"))
        batch_op.drop_index(batch_op.f("ix_rag_eval_run_item_uuid"))
        batch_op.drop_index(batch_op.f("ix_rag_eval_run_item_is_deleted"))
        batch_op.drop_index(batch_op.f("ix_rag_eval_run_item_id"))
        batch_op.drop_index(batch_op.f("ix_rag_eval_run_item_deleted_id"))
        batch_op.drop_index(batch_op.f("ix_rag_eval_run_item_updated_id"))
        batch_op.drop_index(batch_op.f("ix_rag_eval_run_item_created_id"))
        batch_op.drop_index(batch_op.f("ix_rag_eval_run_item_created_time"))
    op.drop_table("rag_eval_run_item")

    with op.batch_alter_table("rag_eval_run", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_rag_eval_run_uuid"))
        batch_op.drop_index(batch_op.f("ix_rag_eval_run_is_deleted"))
        batch_op.drop_index(batch_op.f("ix_rag_eval_run_id"))
        batch_op.drop_index(batch_op.f("ix_rag_eval_run_deleted_id"))
        batch_op.drop_index(batch_op.f("ix_rag_eval_run_updated_id"))
        batch_op.drop_index(batch_op.f("ix_rag_eval_run_created_id"))
        batch_op.drop_index(batch_op.f("ix_rag_eval_run_created_time"))
    op.drop_table("rag_eval_run")

    with op.batch_alter_table("rag_eval_case", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_rag_eval_case_uuid"))
        batch_op.drop_index(batch_op.f("ix_rag_eval_case_is_deleted"))
        batch_op.drop_index(batch_op.f("ix_rag_eval_case_id"))
        batch_op.drop_index(batch_op.f("ix_rag_eval_case_deleted_id"))
        batch_op.drop_index(batch_op.f("ix_rag_eval_case_updated_id"))
        batch_op.drop_index(batch_op.f("ix_rag_eval_case_created_id"))
        batch_op.drop_index(batch_op.f("ix_rag_eval_case_created_time"))
    op.drop_table("rag_eval_case")
