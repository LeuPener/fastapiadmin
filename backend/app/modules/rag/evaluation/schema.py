from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class GoldTargetSchema(BaseModel):
    document_id: int = Field(..., gt=0)
    chunk_index: int | None = Field(default=None, ge=0)


class EvalCaseCreateSchema(BaseModel):
    question: str = Field(..., min_length=1)
    gold_targets: list[GoldTargetSchema] = Field(default_factory=list)
    reference_answer: str | None = None
    enabled: bool = True
    remark: str | None = Field(default=None, max_length=500)


class EvalCaseUpdateSchema(BaseModel):
    question: str | None = Field(default=None, min_length=1)
    gold_targets: list[GoldTargetSchema] | None = None
    reference_answer: str | None = None
    enabled: bool | None = None
    remark: str | None = Field(default=None, max_length=500)


class EvalCaseOutSchema(BaseModel):
    id: int
    question: str
    gold_targets: list[dict[str, Any]] | None = None
    reference_answer: str | None = None
    enabled: bool
    remark: str | None = None
    created_time: datetime | None = None
    updated_time: datetime | None = None

    model_config = {"from_attributes": True}


class EvalCaseQueryParam(BaseModel):
    keyword: str | None = None
    enabled: bool | None = None


class EvalRunRequestSchema(BaseModel):
    modes: Literal["retrieval", "generation", "both"] = "retrieval"
    top_k: int = Field(default=5, ge=1, le=50)
    judge_enabled: bool = False
    case_ids: list[int] | None = Field(default=None, description="为空则跑全部启用用例")


class EvalRunItemOutSchema(BaseModel):
    id: int
    case_id: int | None = None
    question: str
    hit: bool | None = None
    rank: int | None = None
    retrieved: list[dict[str, Any]] | None = None
    generated_answer: str | None = None
    context_summary: str | None = None
    reference_answer: str | None = None
    faithfulness: float | None = None
    relevancy: float | None = None
    correctness: float | None = None
    judge_error: str | None = None

    model_config = {"from_attributes": True}


class EvalRunOutSchema(BaseModel):
    id: int
    modes: str
    top_k: int
    judge_enabled: bool
    case_count: int
    hit_at_k: float | None = None
    mrr: float | None = None
    faithfulness_avg: float | None = None
    relevancy_avg: float | None = None
    correctness_avg: float | None = None
    status: str
    error_message: str | None = None
    config_snapshot: dict[str, Any] | None = None
    created_time: datetime | None = None
    items: list[EvalRunItemOutSchema] | None = None

    model_config = {"from_attributes": True}


class EvalCaseImportSchema(BaseModel):
    cases: list[EvalCaseCreateSchema] = Field(..., min_length=1)
