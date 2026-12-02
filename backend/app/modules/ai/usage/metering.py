"""安全落账：失败只记日志，不抛给主流程。"""

from __future__ import annotations

from typing import Any

from app.config.setting import settings
from app.core.database import async_db_session
from app.core.logger import logger

from .model import AiTokenUsageModel
from .pricing import approx_tokens_from_text


async def record_usage(
    *,
    user_id: int | None,
    username: str | None,
    dept_id: int | None,
    model: str,
    scene: str,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    total_tokens: int | None = None,
    estimated: bool = True,
) -> None:
    if not settings.AI_USAGE_METERING_ENABLED:
        return
    model_name = (model or "").strip() or "unknown"
    scene_name = (scene or "").strip() or "unknown"
    prompt = max(0, int(prompt_tokens or 0))
    completion = max(0, int(completion_tokens or 0))
    total = int(total_tokens) if total_tokens is not None else prompt + completion
    total = max(0, total)
    if total <= 0 and prompt <= 0 and completion <= 0:
        return

    try:
        async with async_db_session() as db:
            row = AiTokenUsageModel(
                user_id=user_id,
                username=(username or None),
                dept_id=dept_id,
                model=model_name[:128],
                scene=scene_name[:32],
                prompt_tokens=prompt,
                completion_tokens=completion,
                total_tokens=total,
                estimated=bool(estimated),
                status=1,
            )
            db.add(row)
            await db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "AI 用量落账失败 scene={} model={} user_id={}: {}",
            scene_name,
            model_name,
            user_id,
            exc,
        )


async def record_chat_usage_safe(
    *,
    auth: Any,
    model: str,
    prompt_text: str,
    completion_text: str,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
) -> None:
    user = getattr(auth, "user", None) if auth is not None else None
    estimated = prompt_tokens is None or completion_tokens is None
    p = int(prompt_tokens) if prompt_tokens is not None else approx_tokens_from_text(prompt_text)
    c = (
        int(completion_tokens)
        if completion_tokens is not None
        else approx_tokens_from_text(completion_text)
    )
    await record_usage(
        user_id=getattr(user, "id", None),
        username=getattr(user, "username", None),
        dept_id=getattr(user, "dept_id", None),
        model=model,
        scene="chat",
        prompt_tokens=p,
        completion_tokens=c,
        estimated=estimated,
    )


async def record_embedding_usage_safe(
    *,
    user_id: int | None = None,
    username: str | None = None,
    dept_id: int | None = None,
    model: str,
    texts: list[str],
) -> None:
    prompt = sum(approx_tokens_from_text(t) for t in texts)
    await record_usage(
        user_id=user_id,
        username=username,
        dept_id=dept_id,
        model=model,
        scene="embedding",
        prompt_tokens=prompt,
        completion_tokens=0,
        estimated=True,
    )
