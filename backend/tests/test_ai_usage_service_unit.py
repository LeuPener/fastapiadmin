from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.modules.ai.usage.schema import UsageSummarySchema
from app.modules.ai.usage.service import AiUsageService


@pytest.mark.asyncio
async def test_summary_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import setting as setting_mod

    monkeypatch.setattr(setting_mod.settings, "AI_TOKEN_PRICE_JSON", "")

    result_one = MagicMock()
    result_one.one.return_value = (0, 0, 0, 0)
    result_all = MagicMock()
    result_all.all.return_value = []

    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[result_one, result_all, result_all])

    auth = SimpleNamespace(user=SimpleNamespace(id=1, is_superuser=True))
    svc = AiUsageService(auth, db)  # type: ignore[arg-type]
    data = await svc.summary(date.today(), date.today())
    assert isinstance(data, UsageSummarySchema)
    assert data.call_count == 0
    assert data.cost_available is False
