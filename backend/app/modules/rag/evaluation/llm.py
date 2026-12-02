"""评测用非流式 LLM 调用（生成答案 / Judge）。"""

from __future__ import annotations

from typing import Any

from openai import AsyncOpenAI

from app.config.setting import settings
from app.core.exceptions import CustomException


def _chat_credentials() -> tuple[str, str, str]:
    api_key = (settings.OPENAI_API_KEY or "").strip()
    base_url = (settings.OPENAI_BASE_URL or "").strip() or None
    model = (settings.OPENAI_MODEL or "").strip()
    if not api_key or not model:
        raise CustomException(msg="对话模型未配置（OPENAI_API_KEY / OPENAI_MODEL），无法生成评测答案")
    return api_key, base_url or "", model


def judge_credentials() -> tuple[str, str, str]:
    """Judge 优先 RAG_EVAL_JUDGE_*，否则回落对话模型。"""
    api_key = (settings.RAG_EVAL_JUDGE_API_KEY or settings.OPENAI_API_KEY or "").strip()
    base_url = (settings.RAG_EVAL_JUDGE_BASE_URL or settings.OPENAI_BASE_URL or "").strip()
    model = (settings.RAG_EVAL_JUDGE_MODEL or settings.OPENAI_MODEL or "").strip()
    if not api_key or not model:
        raise CustomException(msg="Judge 模型未配置，请设置 RAG_EVAL_JUDGE_* 或对话模型配置")
    return api_key, base_url, model


async def chat_completion(
    *,
    prompt: str,
    system: str | None = None,
    temperature: float = 0.2,
    max_tokens: int = 2048,
    api_key: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
) -> str:
    if api_key is None or model is None:
        api_key, base_url_d, model = _chat_credentials()
        base_url = base_url if base_url is not None else base_url_d
    client_kwargs: dict[str, Any] = {
        "api_key": api_key,
        # 评测同步跑批，避免单题卡住整次 run
        "timeout": 60.0,
        "max_retries": 1,
    }
    if base_url:
        client_kwargs["base_url"] = base_url
    client = AsyncOpenAI(**client_kwargs)
    messages: list[dict[str, str]] = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    try:
        resp = await client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
    except Exception as exc:  # noqa: BLE001
        raise CustomException(msg=f"模型调用失败: {exc}") from exc
    choice = (resp.choices or [None])[0]
    content = getattr(getattr(choice, "message", None), "content", None) if choice else None
    return (content or "").strip()


async def generate_answer(prompt: str) -> str:
    return await chat_completion(
        prompt=prompt,
        system="你是企业内部知识库助手。依据给定资料作答，资料不足时明确说明。使用中文。",
        temperature=0.2,
        max_tokens=2048,
    )


async def judge_scores(prompt: str) -> str:
    api_key, base_url, model = judge_credentials()
    return await chat_completion(
        prompt=prompt,
        system="你只输出 JSON 评测结果，不要解释。",
        temperature=0.0,
        max_tokens=512,
        api_key=api_key,
        base_url=base_url or None,
        model=model,
    )
