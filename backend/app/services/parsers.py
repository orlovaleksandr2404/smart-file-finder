import logging
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from docx import Document
from pypdf import PdfReader

logger = logging.getLogger(__name__)

TEXT_EXTENSIONS = {"txt", "pdf", "docx", "pptx"}
MAX_TEXT_CHARS = 200_000


def _read_txt(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "cp1251"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _read_pdf(path: Path) -> str:
    reader = PdfReader(str(path))
    if reader.is_encrypted:
        logger.warning("Пропущен зашифрованный PDF: %s", path)
        return ""

    chunks: list[str] = []
    total_len = 0
    for page in reader.pages:
        text = page.extract_text() or ""
        if text:
            chunks.append(text)
            total_len += len(text)
            if total_len >= MAX_TEXT_CHARS:
                break

    if not chunks:
        logger.warning("PDF без текстового слоя (возможно, скан): %s", path)
        return ""

    return "\n".join(chunks)


def _read_docx(path: Path) -> str:
    doc = Document(str(path))
    parts: list[str] = []

    for paragraph in doc.paragraphs:
        if paragraph.text.strip():
            parts.append(paragraph.text)

    for table in doc.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" | ".join(cells))

    return "\n".join(parts)


def _read_pptx(path: Path) -> str:
    parts: list[str] = []
    with zipfile.ZipFile(path) as zf:
        slide_names = sorted(
            name
            for name in zf.namelist()
            if name.startswith("ppt/slides/slide") and name.endswith(".xml")
        )
        for slide_name in slide_names:
            root = ET.fromstring(zf.read(slide_name))
            texts = [
                elem.text.strip()
                for elem in root.iter()
                if elem.tag.endswith("}t") and elem.text and elem.text.strip()
            ]
            if texts:
                parts.append(" ".join(texts))
    return "\n".join(parts)


def extract_text(path: Path, extension: str) -> str:
    if extension not in TEXT_EXTENSIONS:
        return ""
    try:
        if extension == "txt":
            text = _read_txt(path)
        elif extension == "pdf":
            text = _read_pdf(path)
        elif extension == "docx":
            text = _read_docx(path)
        elif extension == "pptx":
            text = _read_pptx(path)
        else:
            return ""
    except Exception as exc:
        logger.warning("Не удалось извлечь текст из %s: %s", path, exc)
        return ""

    normalized = " ".join(text.split())[:MAX_TEXT_CHARS]
    return normalized.replace("ё", "е").replace("Ё", "Е")
