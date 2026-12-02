"""rag document chunk + parsed_text (JSON embeddings)

Revision ID: 3fb66fead23c
Revises: 807b14900b2e
Create Date: 2026-11-30 23:08:11.448778

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "3fb66fead23c"
down_revision: Union[str, None] = "807b14900b2e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 使用 JSON/JSONB 存向量，避免依赖宿主机 pgvector 扩展（Docker 拉取失败时仍可落地）
    embedding_type = postgresql.JSONB().with_variant(sa.JSON(), "sqlite", "mysql")

    op.create_table(
        "rag_document_chunk",
        sa.Column("document_id", sa.Integer(), nullable=False, comment="源文档ID"),
        sa.Column("chunk_index", sa.Integer(), nullable=False, comment="分块序号"),
        sa.Column("content", sa.Text(), nullable=False, comment="分块文本"),
        sa.Column("embedding", embedding_type, nullable=True, comment="向量(JSON数组)"),
        sa.Column("token_count", sa.Integer(), nullable=True, comment="近似字符/token 数"),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("uuid", sa.String(length=64), nullable=False, comment="UUID全局唯一标识"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, comment="是否已删除(0:未删除 1:已删除)"),
        sa.Column("created_time", sa.DateTime(timezone=True), nullable=False, comment="创建时间"),
        sa.Column("updated_time", sa.DateTime(timezone=True), nullable=False, comment="更新时间"),
        sa.Column("deleted_time", sa.DateTime(timezone=True), nullable=True, comment="删除时间"),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["rag_document.id"],
            name=op.f("fk_rag_document_chunk_document_id_rag_document"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rag_document_chunk")),
        comment="RAG文档分块向量表",
    )
    with op.batch_alter_table("rag_document_chunk", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_rag_document_chunk_created_time"), ["created_time"], unique=False)
        batch_op.create_index(batch_op.f("ix_rag_document_chunk_document_id"), ["document_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_rag_document_chunk_id"), ["id"], unique=False)
        batch_op.create_index(batch_op.f("ix_rag_document_chunk_is_deleted"), ["is_deleted"], unique=False)
        batch_op.create_index(batch_op.f("ix_rag_document_chunk_uuid"), ["uuid"], unique=True)

    with op.batch_alter_table("rag_document", schema=None) as batch_op:
        batch_op.add_column(sa.Column("parsed_text", sa.Text(), nullable=True, comment="解析后的纯文本"))
        batch_op.add_column(
            sa.Column(
                "chunk_count",
                sa.Integer(),
                nullable=False,
                server_default="0",
                comment="分块数量",
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("rag_document", schema=None) as batch_op:
        batch_op.drop_column("chunk_count")
        batch_op.drop_column("parsed_text")

    with op.batch_alter_table("rag_document_chunk", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_rag_document_chunk_uuid"))
        batch_op.drop_index(batch_op.f("ix_rag_document_chunk_is_deleted"))
        batch_op.drop_index(batch_op.f("ix_rag_document_chunk_id"))
        batch_op.drop_index(batch_op.f("ix_rag_document_chunk_document_id"))
        batch_op.drop_index(batch_op.f("ix_rag_document_chunk_created_time"))

    op.drop_table("rag_document_chunk")
