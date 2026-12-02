"""RAG 文本清洗单测。"""

from app.modules.rag.document.cleaner import clean_text


def test_clean_html_entities_and_tags() -> None:
    raw = "你好&nbsp;<br>世界<script>x</script>"
    out = clean_text(raw)
    assert "&nbsp;" not in out
    assert "<br>" not in out.lower()
    assert "<script>" not in out.lower()
    assert "你好" in out and "世界" in out


def test_clean_compresses_blank_lines_and_spaces() -> None:
    raw = "第一行\n\n\n\n第二行\t\t中间"
    out = clean_text(raw)
    assert "\n\n\n" not in out
    assert "\t" not in out
    assert "第一行" in out and "第二行" in out
    assert "中间" in out


def test_clean_control_chars_and_nfkc() -> None:
    raw = "Ａ\x00Ｂ　　Ｃ"  # 全角 + NUL + 全角空格
    out = clean_text(raw)
    assert "\x00" not in out
    assert "A" in out or "Ａ" not in out or "A" in out  # NFKC 后多为半角
    assert out  # 非空


def test_clean_empty_after_noise() -> None:
    assert clean_text("   \n\n\t  ") == ""
    assert clean_text("<br>&nbsp;") == ""


def test_clean_disabled_passthrough_strip_only() -> None:
    raw = "  保留<br>标签  "
    out = clean_text(raw, enabled=False)
    assert out == "保留<br>标签"
