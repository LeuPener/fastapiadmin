"""Judge Model 响应解析与分数聚合。"""

from __future__ import annotations

import json
import re
from typing import Any


_JSON_BLOCK = re.compile(r"\{[\s\S]*\}")


def _clamp01(value: Any) -> float | None:
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    if n != n:  # NaN
        return None
    return max(0.0, min(1.0, n))


def parse_judge_response(raw: str | None) -> dict[str, float | None]:
    """从 Judge 文本中解析 faithfulness / relevancy / correctness。

    非法 JSON 或缺维时对应字段为 None，不抛异常、不填满分。
    """
    result: dict[str, float | None] = {
        "faithfulness": None,
        "relevancy": None,
        "correctness": None,
    }
    if not raw or not str(raw).strip():
        return result
    text = str(raw).strip()
    payload: Any = None
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        m = _JSON_BLOCK.search(text)
        if m:
            try:
                payload = json.loads(m.group(0))
            except json.JSONDecodeError:
                return result
        else:
            return result
    if not isinstance(payload, dict):
        return result
    # 兼容别名
    mapping = {
        "faithfulness": ("faithfulness", "faithful", "faithfulness_score"),
        "relevancy": ("relevancy", "answer_relevancy", "relevance", "relevancy_score"),
        "correctness": ("correctness", "correct", "correctness_score"),
    }
    for key, aliases in mapping.items():
        for alias in aliases:
            if alias in payload:
                result[key] = _clamp01(payload.get(alias))
                break
    return result


def average_scores(items: list[dict[str, float | None]], key: str) -> float | None:
    """对非空分数求平均；全部缺失返回 None。失败题应传入 None 从而被跳过。"""
    vals = [float(v) for it in items if (v := it.get(key)) is not None]
    if not vals:
        return None
    return sum(vals) / len(vals)


def build_judge_prompt(
    *,
    question: str,
    context: str,
    answer: str,
    reference: str | None = None,
) -> str:
    """构造要求 JSON 输出的 Judge 提示。"""
    ref_block = ""
    if reference and reference.strip():
        ref_block = f"\n【参考答案】\n{reference.strip()}\n"
    return (
        "你是严格的 RAG 答案评测员。根据问题、检索上下文与模型答案打分。"
        "只输出一个 JSON 对象，不要其它文字。字段为 0~1 的小数：\n"
        '{"faithfulness":0.0,"relevancy":0.0,"correctness":0.0}\n'
        "faithfulness=答案是否忠于上下文（不编造）；"
        "relevancy=答案是否针对问题；"
        "correctness=相对参考答案的正确程度（无参考答案时填 null）。\n\n"
        f"【问题】\n{question.strip()}\n\n"
        f"【检索上下文】\n{context.strip() or '（无）'}\n"
        f"{ref_block}"
        f"【模型答案】\n{answer.strip()}\n"
    )
