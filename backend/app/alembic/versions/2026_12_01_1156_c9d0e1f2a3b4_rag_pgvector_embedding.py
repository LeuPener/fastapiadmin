"""rag_document_chunk embedding JSONB -> pgvector

Revision ID: c9d0e1f2a3b4
Revises: b63a7c773a69
Create Date: 2026-12-01 11:56:00.000000

"""

from typing import Sequence, Union

from alembic import op
from sqlalchemy import text


revision: str = "c9d0e1f2a3b4"
down_revision: Union[str, None] = "b63a7c773a69"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# 与 settings.EMBEDDING_DIMENSIONS / model.RAG_EMBEDDING_DIM 对齐；改维度需新迁移
EMBEDDING_DIM = 1024


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))

    op.execute(
        text(
            f"""
            ALTER TABLE rag_document_chunk
            ADD COLUMN IF NOT EXISTS embedding_vec vector({EMBEDDING_DIM})
            """
        )
    )

    op.execute(
        text(
            f"""
            UPDATE rag_document_chunk
            SET embedding_vec = (embedding::text)::vector
            WHERE embedding IS NOT NULL
              AND jsonb_typeof(embedding) = 'array'
              AND jsonb_array_length(embedding) = {EMBEDDING_DIM}
            """
        )
    )

    op.execute(
        text(
            """
            UPDATE rag_document d
            SET status = 3,
                error_message = '向量迁移失败或维度不符，请重新索引',
                chunk_count = 0,
                updated_time = NOW()
            WHERE d.status = 2
              AND EXISTS (
                SELECT 1 FROM rag_document_chunk c
                WHERE c.document_id = d.id
                  AND c.embedding IS NOT NULL
                  AND c.embedding_vec IS NULL
              )
            """
        )
    )
    op.execute(
        text(
            """
            DELETE FROM rag_document_chunk c
            USING rag_document d
            WHERE c.document_id = d.id
              AND d.status = 3
              AND d.error_message = '向量迁移失败或维度不符，请重新索引'
            """
        )
    )

    op.execute(text("ALTER TABLE rag_document_chunk DROP COLUMN IF EXISTS embedding"))
    op.execute(text("ALTER TABLE rag_document_chunk RENAME COLUMN embedding_vec TO embedding"))

    op.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS ix_rag_chunk_embedding_hnsw
            ON rag_document_chunk
            USING hnsw (embedding vector_cosine_ops)
            """
        )
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute(text("DROP INDEX IF EXISTS ix_rag_chunk_embedding_hnsw"))
    op.execute(text("ALTER TABLE rag_document_chunk ADD COLUMN IF NOT EXISTS embedding_json jsonb"))
    op.execute(
        text(
            """
            UPDATE rag_document_chunk
            SET embedding_json = to_jsonb(embedding::float4[])
            WHERE embedding IS NOT NULL
            """
        )
    )
    op.execute(text("ALTER TABLE rag_document_chunk DROP COLUMN IF EXISTS embedding"))
    op.execute(text("ALTER TABLE rag_document_chunk RENAME COLUMN embedding_json TO embedding"))
