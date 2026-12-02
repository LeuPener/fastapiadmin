"""模型单价解析与费用估算。"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ModelPrice:
    input_per_1m: float
    output_per_1m: float
    currency: str = "CNY"


def parse_price_table(raw: str | dict[str, Any] | None) -> dict[str, ModelPrice]:
    """解析 AI_TOKEN_PRICE_JSON；非法内容返回空表。"""
    if not raw:
        return {}
    data: Any = raw
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return {}
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            return {}
    if not isinstance(data, dict):
        return {}

    out: dict[str, ModelPrice] = {}
    for model, cfg in data.items():
        if not isinstance(cfg, dict):
            continue
        try:
            inp = float(cfg.get("input_per_1m", cfg.get("input", 0)) or 0)
            outp = float(cfg.get("output_per_1m", cfg.get("output", 0)) or 0)
            currency = str(cfg.get("currency") or "CNY")
        except (TypeError, ValueError):
            continue
        out[str(model)] = ModelPrice(input_per_1m=inp, output_per_1m=outp, currency=currency)
    return out


def estimate_cost(
    *,
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    price_table: dict[str, ModelPrice],
) -> tuple[float | None, str | None, bool]:
    """返回 (cost, currency, cost_available)。无单价时 cost=None。"""
    price = price_table.get(model) or price_table.get("*")
    if price is None:
        return None, None, False
    cost = (max(0, prompt_tokens) / 1_000_000.0) * price.input_per_1m + (
        max(0, completion_tokens) / 1_000_000.0
    ) * price.output_per_1m
    return float(cost), price.currency, True


def approx_tokens_from_text(text: str) -> int:
    """无官方 usage 时的粗估：中英混合按字符近似。"""
    raw = text or ""
    if not raw:
        return 0
    # 约 1 token ≈ 1.5 汉字 / 4 英文字符；取偏保守的字符数
    return max(1, len(raw))
