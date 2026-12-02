from datetime import date, datetime

from pydantic import BaseModel, Field


class UsageRangeQuery(BaseModel):
    date_from: date | None = Field(default=None, description="开始日期(含)")
    date_to: date | None = Field(default=None, description="结束日期(含)")


class UsageSummarySchema(BaseModel):
    call_count: int = 0
    total_tokens: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    estimated_cost: float | None = None
    currency: str | None = None
    cost_available: bool = False
    chat_tokens: int = 0
    embedding_tokens: int = 0
    cost_hint: str | None = None


class UsageTrendPointSchema(BaseModel):
    day: date
    call_count: int = 0
    total_tokens: int = 0
    estimated_cost: float | None = None


class UsageBreakdownItemSchema(BaseModel):
    key: str
    label: str
    call_count: int = 0
    total_tokens: int = 0
    estimated_cost: float | None = None


class UsageListItemSchema(BaseModel):
    id: int
    user_id: int | None = None
    username: str | None = None
    model: str
    scene: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated: bool
    estimated_cost: float | None = None
    created_time: datetime
