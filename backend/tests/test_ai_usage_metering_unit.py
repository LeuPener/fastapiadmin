from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.modules.ai.usage import metering as metering_mod


@pytest.mark.asyncio
async def test_record_usage_success(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import setting as setting_mod

    monkeypatch.setattr(setting_mod.settings, "AI_USAGE_METERING_ENABLED", True)

    db = MagicMock()
    db.add = MagicMock()
    db.commit = AsyncMock()
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=db)
    cm.__aexit__ = AsyncMock(return_value=None)

    with patch.object(metering_mod, "async_db_session", return_value=cm):
        await metering_mod.record_usage(
            user_id=1,
            username="u",
            dept_id=2,
            model="m",
            scene="chat",
            prompt_tokens=10,
            completion_tokens=20,
            estimated=True,
        )
    db.add.assert_called_once()
    db.commit.assert_awaited()


@pytest.mark.asyncio
async def test_record_usage_failure_swallowed(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import setting as setting_mod

    monkeypatch.setattr(setting_mod.settings, "AI_USAGE_METERING_ENABLED", True)
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(side_effect=RuntimeError("db down"))
    cm.__aexit__ = AsyncMock(return_value=None)

    with patch.object(metering_mod, "async_db_session", return_value=cm):
        await metering_mod.record_usage(
            user_id=1,
            username="u",
            dept_id=None,
            model="m",
            scene="chat",
            prompt_tokens=1,
            completion_tokens=1,
        )
