from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, BigInteger, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config.setting import settings
from app.core.base_model import ModelMixin, UserMixin

# 与 Alembic 迁移中 vector(n) 锁定；改维度须新迁移 + 全量重索引
RAG_EMBEDDING_DIM = int(settings.EMBEDDING_DIMENSIONS or 1024)

# Postgres 用 pgvector；MySQL/SQLite 回退 JSON（向量检索主路径仍仅 Postgres）
_EmbeddingType = Vector(RAG_EMBEDDING_DIM).with_variant(JSON(), "mysql").with_variant(JSON(), "sqlite")


class RagDocumentModel(ModelMixin, UserMixin):
    """RAG 知识库源文档表。"""

    __tablename__: str = "rag_document"
    __table_args__: dict[str, str] = {"comment": "RAG知识库源文档表"}

    title: Mapped[str] = mapped_column(String(200), nullable=False, index=True, comment="文档标题")
    filename: Mapped[str] = mapped_column(String(255), nullable=False, comment="原始文件名")
    stored_name: Mapped[str] = mapped_column(String(255), nullable=False, comment="存储文件名")
    content_type: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="MIME类型")
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, comment="文件大小(字节)")
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False, comment="相对存储路径")
    file_url: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="访问URL")
    # 0=已上传 1=处理中 2=就绪 3=失败
    status: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, index=True, comment="状态(0已上传 1处理中 2就绪 3失败)"
    )
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="错误摘要")
    description: Mapped[str | None] = mapped_column(Text, nullable=True, comment="备注")
    parsed_text: Mapped[str | None] = mapped_column(Text, nullable=True, comment="解析后的纯文本")
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="分块数量")

    chunks: Mapped[list["RagDocumentChunkModel"]] = relationship(
        "RagDocumentChunkModel",
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class RagDocumentChunkModel(ModelMixin):
    """RAG 文档分块与向量（Postgres: pgvector；其他方言: JSON）。"""

    __tablename__: str = "rag_document_chunk"
    __table_args__ = (
        # 声明 HNSW，避免启动时 autogenerate 误删手工创建的向量索引
        Index(
            "ix_rag_chunk_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        {"comment": "RAG文档分块向量表"},
    )

    document_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("rag_document.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="源文档ID",
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="分块序号")
    content: Mapped[str] = mapped_column(Text, nullable=False, comment="分块文本")
    embedding: Mapped[list[float] | Any | None] = mapped_column(
        _EmbeddingType,
        nullable=True,
        # 迁移后列注释为空；避免启动 autogenerate 仅因 comment 漂移反复出迁移
    )
    token_count: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="近似字符/token 数")

    document: Mapped[RagDocumentModel] = relationship("RagDocumentModel", back_populates="chunks")
