"""Embedding 客户端：

- 远程 OpenAI 兼容 API
- ``local:hash``：免下载的确定性哈希向量（立即可用）
- ``local:BAAI/...``：fastembed 本地模型（需能下载模型）
"""

from __future__ import annotations

import asyncio
import hashlib
import math
import re
from functools import lru_cache

from openai import AsyncOpenAI

from app.config.setting import settings
from app.core.exceptions import CustomException


def _model_name() -> str:
    return (settings.OPENAI_EMBEDDING_MODEL or "").strip()


def _is_local_embedding() -> bool:
    model = _model_name()
    base = (settings.OPENAI_EMBEDDING_BASE_URL or "").strip().lower()
    return model.startswith("local:") or base in {"local", "fastembed", "hash"}


def _is_hash_embedding() -> bool:
    model = _model_name().lower()
    base = (settings.OPENAI_EMBEDDING_BASE_URL or "").strip().lower()
    return model in {"local:hash", "hash"} or base == "hash" or model.endswith(":hash")


def _embedding_api_key() -> str:
    return (settings.OPENAI_EMBEDDING_API_KEY or settings.OPENAI_API_KEY or "").strip()


def embedding_configured() -> bool:
    model = _model_name()
    if not model:
        return False
    if _is_local_embedding():
        return True
    return bool(_embedding_api_key() and (settings.OPENAI_EMBEDDING_BASE_URL or settings.OPENAI_BASE_URL))


def _hash_embed_one(text: str, dim: int) -> list[float]:
    """字符 n-gram 特征哈希 → 固定维度单位向量（无需外网模型）。"""
    vec = [0.0] * dim
    norm_text = re.sub(r"\s+", "", (text or "").lower())
    if not norm_text:
        vec[0] = 1.0
        return vec

    grams: list[str] = []
    # 单字 + 二字，覆盖中文短文本
    for i, ch in enumerate(norm_text):
        grams.append(ch)
        if i + 1 < len(norm_text):
            grams.append(norm_text[i : i + 2])

    for g in grams:
        digest = hashlib.blake2b(g.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vec[idx] += sign

    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


def _embed_hash_sync(texts: list[str]) -> list[list[float]]:
    dim = settings.EMBEDDING_DIMENSIONS
    return [_hash_embed_one(t, dim) for t in texts]


@lru_cache(maxsize=2)
def _local_model(model_name: str):
    try:
        from fastembed import TextEmbedding
    except ImportError as exc:  # pragma: no cover
        raise CustomException(msg="未安装 fastembed，无法使用本地语义向量；可改用 local:hash") from exc
    return TextEmbedding(model_name=model_name)


def _resolve_fastembed_model_name() -> str:
    model = _model_name()
    if model.startswith("local:"):
        name = model[len("local:") :].strip()
        if name and name.lower() != "hash":
            return name
    return "BAAI/bge-small-zh-v1.5"


def _embed_fastembed_sync(texts: list[str]) -> list[list[float]]:
    model = _local_model(_resolve_fastembed_model_name())
    return [list(map(float, vec)) for vec in model.embed(texts)]


async def embed_texts(texts: list[str]) -> list[list[float]]:
    """批量生成向量；未配置或调用失败时抛 CustomException。"""
    if not _model_name():
        raise CustomException(msg="未配置 OPENAI_EMBEDDING_MODEL，无法向量化")

    if _is_hash_embedding():
        vectors = await asyncio.to_thread(_embed_hash_sync, texts)
    elif _is_local_embedding():
        try:
            vectors = await asyncio.to_thread(_embed_fastembed_sync, texts)
        except CustomException:
            raise
        except Exception as exc:  # noqa: BLE001
            raise CustomException(
                msg=f"本地 Embedding 失败（可改 OPENAI_EMBEDDING_MODEL=local:hash）: {exc}"
            ) from exc
    else:
        api_key = _embedding_api_key()
        if not api_key:
            raise CustomException(msg="未配置 OPENAI_EMBEDDING_API_KEY / OPENAI_API_KEY，无法向量化")
        base_url = (settings.OPENAI_EMBEDDING_BASE_URL or settings.OPENAI_BASE_URL or "").rstrip("/")
        if not base_url:
            raise CustomException(msg="未配置 Embedding Base URL（OPENAI_EMBEDDING_BASE_URL / OPENAI_BASE_URL）")

        client = AsyncOpenAI(api_key=api_key, base_url=base_url)
        create_kwargs: dict = {
            "model": settings.OPENAI_EMBEDDING_MODEL,
            "input": texts,
        }
        # Qwen3-Embedding 等支持自定义维度；传入以与 EMBEDDING_DIMENSIONS 对齐
        if settings.EMBEDDING_DIMENSIONS > 0:
            create_kwargs["dimensions"] = settings.EMBEDDING_DIMENSIONS
        try:
            resp = await client.embeddings.create(**create_kwargs)
        except Exception as exc:  # noqa: BLE001
            raise CustomException(msg=f"Embedding 调用失败: {exc}") from exc
        finally:
            await client.close()

        vectors = [item.embedding for item in sorted(resp.data, key=lambda x: x.index)]

    if len(vectors) != len(texts):
        raise CustomException(msg="Embedding 返回数量与输入不一致")

    dim = settings.EMBEDDING_DIMENSIONS
    for vec in vectors:
        if len(vec) != dim:
            raise CustomException(
                msg=f"Embedding 维度 {len(vec)} 与配置 EMBEDDING_DIMENSIONS={dim} 不一致"
            )

    try:
        from app.modules.ai.usage.metering import record_embedding_usage_safe

        await record_embedding_usage_safe(
            model=_model_name() or "embedding",
            texts=texts,
        )
    except Exception:  # noqa: BLE001 — 计量不得影响向量化
        pass

    return vectors
