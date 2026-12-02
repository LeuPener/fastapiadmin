"""解析文本清洗：切分 / 向量化前的确定性去噪。"""

from __future__ import annotations

import html
import re
import unicodedata

# 保留换行与制表；去掉其余 C0/C1 控制字符
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
# 完整标签形态，避免误伤裸 `<` 比较符
_HTML_TAG = re.compile(r"</?[A-Za-z][^>]*>")
_MULTI_SPACE = re.compile(r"[^\S\n]+")
_MULTI_BLANK_LINES = re.compile(r"\n{3,}")


def clean_text(text: str, *, enabled: bool = True) -> str:
    """清洗解析文本。

    ``enabled=False`` 时仅做首尾 strip（直通扩展清洗）。
    清洗后为空字符串时由调用方判定失败。
    """
    if text is None:
        return ""
    if not enabled:
        return text.strip()

    # 1) Unicode 兼容归一（全角空格等）
    out = unicodedata.normalize("NFKC", text)
    # 2) 控制字符
    out = _CONTROL_CHARS.sub("", out)
    # 统一换行
    out = out.replace("\r\n", "\n").replace("\r", "\n")
    # 3) HTML 实体 + 残留标签
    out = html.unescape(out)
    out = _HTML_TAG.sub(" ", out)
    # 4) 行内空白压缩；连续空行压到最多两个换行（即一行空行）
    out = _MULTI_SPACE.sub(" ", out)
    out = _MULTI_BLANK_LINES.sub("\n\n", out)
    # 5) 首尾
    return out.strip()
