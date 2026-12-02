"""按扩展名解析本地源文件为纯文本。"""

from pathlib import Path

from app.core.exceptions import CustomException

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".doc", ".md", ".txt", ".html", ".htm"}


def parse_file(path: Path) -> str:
    """解析文件为纯文本；失败抛 CustomException。"""
    if not path.is_file():
        raise CustomException(msg="源文件不存在或不可读")

    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise CustomException(msg=f"不支持的文件类型: {ext or '(无扩展名)'}")

    try:
        if ext == ".pdf":
            text = _parse_pdf(path)
        elif ext in {".docx", ".doc"}:
            text = _parse_docx(path)
        elif ext in {".html", ".htm"}:
            text = _parse_html(path)
        else:
            text = path.read_text(encoding="utf-8", errors="ignore")
    except CustomException:
        raise
    except Exception as exc:  # noqa: BLE001 — 统一包装为业务错误
        raise CustomException(msg=f"文档解析失败: {exc}") from exc

    cleaned = (text or "").strip()
    if not cleaned:
        raise CustomException(msg="未能从文件中提取有效文本")
    return cleaned


def _parse_pdf(path: Path) -> str:
    from langchain_community.document_loaders import PyPDFLoader

    docs = PyPDFLoader(str(path)).load()
    return "\n".join((d.page_content or "").strip() for d in docs if d.page_content)


def _parse_docx(path: Path) -> str:
    import docx2txt

    return docx2txt.process(str(path)) or ""


def _parse_html(path: Path) -> str:
    import re

    raw = path.read_text(encoding="utf-8", errors="ignore")
    no_script = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", raw)
    return re.sub(r"<[^>]+>", " ", no_script)
