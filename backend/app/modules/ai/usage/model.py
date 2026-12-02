from sqlalchemy import Boolean, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base_model import ModelMixin


class AiTokenUsageModel(ModelMixin):
    """AI Token 用量明细（聊天 / Embedding）。"""

    __tablename__: str = "ai_token_usage"
    __table_args__ = (
        Index("ix_ai_token_usage_created_scene", "created_time", "scene"),
        Index("ix_ai_token_usage_user_created", "user_id", "created_time"),
        Index("ix_ai_token_usage_model_created", "model", "created_time"),
        {"comment": "AI Token用量明细表"},
    )

    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True, comment="调用用户ID")
    username: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="调用用户名快照")
    dept_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True, comment="部门ID快照")
    model: Mapped[str] = mapped_column(String(128), nullable=False, index=True, comment="模型标识")
    scene: Mapped[str] = mapped_column(String(32), nullable=False, index=True, comment="场景 chat|embedding")
    prompt_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="输入token")
    completion_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="输出token")
    total_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="合计token")
    estimated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, comment="是否估算用量")
    status: Mapped[int] = mapped_column(Integer, nullable=False, default=1, comment="状态(1有效)")
