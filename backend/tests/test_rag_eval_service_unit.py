"""评测服务校验逻辑（不打真实检索/LLM）。"""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.exceptions import CustomException
from app.modules.rag.evaluation.schema import EvalRunRequestSchema
from app.modules.rag.evaluation.service import RagEvalService


@pytest.mark.asyncio
async def test_run_empty_cases_raises() -> None:
    auth = SimpleNamespace(user=SimpleNamespace(id=1))
    db = MagicMock()
    svc = RagEvalService(auth, db)  # type: ignore[arg-type]
    svc._load_cases = AsyncMock(return_value=[])  # type: ignore[method-assign]
    with pytest.raises(CustomException) as ei:
        await svc.run_evaluation(EvalRunRequestSchema(modes="retrieval", top_k=5))
    assert "没有可评测" in ei.value.msg


@pytest.mark.asyncio
async def test_run_retrieval_requires_gold() -> None:
    auth = SimpleNamespace(user=SimpleNamespace(id=1))
    db = MagicMock()
    svc = RagEvalService(auth, db)  # type: ignore[arg-type]
    case = SimpleNamespace(id=1, question="q", gold_targets=[], enabled=True, reference_answer=None)
    svc._load_cases = AsyncMock(return_value=[case])  # type: ignore[method-assign]
    with pytest.raises(CustomException) as ei:
        await svc.run_evaluation(EvalRunRequestSchema(modes="retrieval", top_k=5))
    assert "gold" in ei.value.msg


@pytest.mark.asyncio
async def test_run_both_mode_accepted_in_schema() -> None:
    req = EvalRunRequestSchema(modes="both", top_k=3, judge_enabled=True)
    assert req.modes == "both"
    assert req.judge_enabled is True
