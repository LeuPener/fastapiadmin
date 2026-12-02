from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base_model import JSONType, ModelMixin, UserMixin


class RagEvalCaseModel(ModelMixin, UserMixin):
    """RAG 评测题集用例。"""

    __tablename__: str = "rag_eval_case"
    __table_args__: dict[str, str] = {"comment": "RAG评测题集"}

    question: Mapped[str] = mapped_column(Text, nullable=False, comment="评测问题")
    gold_targets: Mapped[list | dict | None] = mapped_column(
        JSONType, nullable=True, comment="gold命中目标[{document_id,chunk_index?}]"
    )
    reference_answer: Mapped[str | None] = mapped_column(Text, nullable=True, comment="参考答案")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, comment="是否启用")
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="备注")


class RagEvalRunModel(ModelMixin, UserMixin):
    """RAG 评测运行汇总。"""

    __tablename__: str = "rag_eval_run"
    __table_args__: dict[str, str] = {"comment": "RAG评测运行"}

    modes: Mapped[str] = mapped_column(
        String(32), nullable=False, default="retrieval", comment="retrieval|generation|both"
    )
    top_k: Mapped[int] = mapped_column(Integer, nullable=False, default=5, comment="检索TopK")
    judge_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, comment="是否启用Judge")
    case_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="用例数")
    hit_at_k: Mapped[float | None] = mapped_column(Float, nullable=True, comment="Hit@K")
    mrr: Mapped[float | None] = mapped_column(Float, nullable=True, comment="MRR")
    faithfulness_avg: Mapped[float | None] = mapped_column(Float, nullable=True, comment="Faithfulness均值")
    relevancy_avg: Mapped[float | None] = mapped_column(Float, nullable=True, comment="Relevancy均值")
    correctness_avg: Mapped[float | None] = mapped_column(Float, nullable=True, comment="Correctness均值")
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", comment="pending|running|completed|failed"
    )
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="错误摘要")
    config_snapshot: Mapped[dict | list | None] = mapped_column(JSONType, nullable=True, comment="配置快照")

    items: Mapped[list["RagEvalRunItemModel"]] = relationship(
        "RagEvalRunItemModel",
        back_populates="run",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class RagEvalRunItemModel(ModelMixin, UserMixin):
    """RAG 评测运行逐题明细。"""

    __tablename__: str = "rag_eval_run_item"
    __table_args__: dict[str, str] = {"comment": "RAG评测运行明细"}

    run_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("rag_eval_run.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="运行ID",
    )
    case_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True, comment="用例ID")
    question: Mapped[str] = mapped_column(Text, nullable=False, comment="问题快照")
    hit: Mapped[bool | None] = mapped_column(Boolean, nullable=True, comment="是否命中")
    rank: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="首次命中排名")
    retrieved: Mapped[list | dict | None] = mapped_column(JSONType, nullable=True, comment="Top-K摘要")
    generated_answer: Mapped[str | None] = mapped_column(Text, nullable=True, comment="生成答案")
    context_summary: Mapped[str | None] = mapped_column(Text, nullable=True, comment="上下文摘要")
    reference_answer: Mapped[str | None] = mapped_column(Text, nullable=True, comment="参考答案快照")
    faithfulness: Mapped[float | None] = mapped_column(Float, nullable=True, comment="Faithfulness")
    relevancy: Mapped[float | None] = mapped_column(Float, nullable=True, comment="Answer Relevancy")
    correctness: Mapped[float | None] = mapped_column(Float, nullable=True, comment="Correctness")
    judge_error: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="Judge错误")

    run: Mapped[RagEvalRunModel] = relationship("RagEvalRunModel", back_populates="items")
