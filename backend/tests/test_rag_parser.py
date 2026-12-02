"""RAG 文档解析单测。"""

from pathlib import Path

import pytest

from app.core.exceptions import CustomException
from app.modules.rag.document.parser import parse_file


def test_parse_txt_success(tmp_path: Path) -> None:
    path = tmp_path / "sample.txt"
    path.write_text("你好，这是 RAG 测试文档。\n第二行内容。", encoding="utf-8")
    text = parse_file(path)
    assert "RAG 测试文档" in text
    assert "第二行" in text


def test_parse_md_success(tmp_path: Path) -> None:
    path = tmp_path / "note.md"
    path.write_text("# 标题\n\n正文段落。", encoding="utf-8")
    text = parse_file(path)
    assert "标题" in text
    assert "正文" in text


def test_parse_html_success(tmp_path: Path) -> None:
    path = tmp_path / "page.html"
    path.write_text("<html><body><p>Hello HTML</p><script>x=1</script></body></html>", encoding="utf-8")
    text = parse_file(path)
    assert "Hello HTML" in text
    assert "x=1" not in text


def test_parse_empty_fails(tmp_path: Path) -> None:
    path = tmp_path / "empty.txt"
    path.write_text("   \n  ", encoding="utf-8")
    with pytest.raises(CustomException, match="有效文本"):
        parse_file(path)


def test_parse_missing_file_fails(tmp_path: Path) -> None:
    with pytest.raises(CustomException, match="不存在"):
        parse_file(tmp_path / "nope.txt")


def test_parse_unsupported_fails(tmp_path: Path) -> None:
    path = tmp_path / "a.bin"
    path.write_bytes(b"\x00\x01")
    with pytest.raises(CustomException, match="不支持"):
        parse_file(path)


def test_parse_corrupt_pdf_fails(tmp_path: Path) -> None:
    path = tmp_path / "bad.pdf"
    path.write_bytes(b"%PDF-1.4 not a real pdf")
    with pytest.raises(CustomException):
        parse_file(path)
