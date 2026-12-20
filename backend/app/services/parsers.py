from pathlib import Path
from pypdf import PdfReader
from docx import Document

TEXT_EXTENSIONS = {"txt", "pdf", "docx"}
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
        else:
            return ""
    except Exception:
        return ""

    normalized = " ".join(text.split())[:MAX_TEXT_CHARS]
    return normalized.replace("ё", "е").replace("Ё", "Е")
