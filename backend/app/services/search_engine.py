import html
import re

from app.db import get_connection
from app.schemas import ParsedFilters, SearchResultItem

MARK_OPEN = "[[MARK_OPEN]]"
MARK_CLOSE = "[[MARK_CLOSE]]"


def _format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} Б"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} КБ"
    return f"{size_bytes / (1024 * 1024):.1f} МБ"


def _norm(text: str) -> str:
    return text.lower().replace("ё", "е")


def _prepare_fts_tokens(keywords: list[str]) -> list[str]:
    tokens: list[str] = []
    for kw in keywords:
        parts = re.findall(r"[а-яёa-z0-9]+", _norm(kw))
        for part in parts:
            if len(part) >= 2:
                stem = part[:-1] if len(part) >= 6 else part
                tokens.append(f'"{stem}"*')
    return tokens


def _format_snippet(raw_snippet: str | None, content_text: str) -> str:
    if raw_snippet and MARK_OPEN in raw_snippet:
        escaped = html.escape(raw_snippet)
        return escaped.replace(MARK_OPEN, "<mark>").replace(MARK_CLOSE, "</mark>")

    if content_text:
        preview = content_text[:200].strip()
        if len(content_text) > 200:
            preview += "..."
        return html.escape(preview)

    return "Текстовое содержимое не извлечено (совпадение по метаданным или имени файла)."


def _build_match_reasons(
    row: dict,
    filters: ParsedFilters,
    fallback_used: bool,
) -> list[str]:
    reasons: list[str] = []

    if filters.extensions and row["extension"]:
        reasons.append(f"Тип файла: {row['extension'].upper()}")

    if filters.date_from or filters.date_to:
        date_from = filters.date_from or "..."
        date_to = filters.date_to or "..."
        reasons.append(f"Изменён в период {date_from} — {date_to}")

    if filters.min_size_bytes is not None or filters.max_size_bytes is not None:
        reasons.append(f"Размер подходит ({_format_size(row['size_bytes'])})")

    if filters.keywords:
        name_lower = _norm(row["name"])
        content_lower = _norm(row["content_text"] or "")
        matched_in_name: list[str] = []
        matched_in_text: list[str] = []

        for kw in filters.keywords:
            clean_kw = _norm(kw)
            stem = clean_kw[:-1] if len(clean_kw) >= 6 else clean_kw
            if stem in name_lower:
                matched_in_name.append(kw)
            if stem in content_lower:
                matched_in_text.append(kw)

        if matched_in_name:
            reasons.append(f"В имени файла: {', '.join(matched_in_name)}")
        if matched_in_text:
            reasons.append(f"Найдено в тексте: {', '.join(matched_in_text)}")

    if fallback_used:
        reasons.append("Резервный поиск (без AI)")

    if not reasons:
        reasons.append("Совпадение по индексу")

    return reasons


def _run_sql_search(
    filters: ParsedFilters,
    fts_expr: str | None,
    limit: int,
) -> list[dict]:
    where_clauses: list[str] = []
    params: list[object] = []

    if filters.extensions:
        placeholders = ", ".join("?" for _ in filters.extensions)
        where_clauses.append(f"f.extension IN ({placeholders})")
        params.extend(filters.extensions)

    if filters.date_from:
        where_clauses.append("f.modified_at >= ?")
        params.append(filters.date_from)

    if filters.date_to:
        where_clauses.append("f.modified_at <= ?")
        params.append(f"{filters.date_to}T23:59:59")

    if filters.min_size_bytes is not None:
        where_clauses.append("f.size_bytes >= ?")
        params.append(filters.min_size_bytes)

    if filters.max_size_bytes is not None:
        where_clauses.append("f.size_bytes <= ?")
        params.append(filters.max_size_bytes)

    if fts_expr:
        sql = f"""
            SELECT
                f.id,
                f.name,
                f.path,
                f.extension,
                f.size_bytes,
                f.modified_at,
                f.content_text,
                snippet(files_fts, 1, '{MARK_OPEN}', '{MARK_CLOSE}', '...', 24) AS raw_snippet,
                bm25(files_fts) AS rank
            FROM files_fts
            JOIN files f ON f.id = files_fts.rowid
            WHERE files_fts MATCH ?
        """
        query_params: list[object] = [fts_expr]
        if where_clauses:
            sql += " AND " + " AND ".join(where_clauses)
            query_params.extend(params)
        sql += " ORDER BY rank ASC, f.modified_at DESC LIMIT ?"
        query_params.append(limit)
    else:
        sql = """
            SELECT
                f.id,
                f.name,
                f.path,
                f.extension,
                f.size_bytes,
                f.modified_at,
                f.content_text,
                NULL AS raw_snippet
            FROM files f
        """
        query_params = list(params)
        if where_clauses:
            sql += " WHERE " + " AND ".join(where_clauses)
        sql += " ORDER BY f.modified_at DESC LIMIT ?"
        query_params.append(limit)

    with get_connection() as conn:
        rows = conn.execute(sql, query_params).fetchall()
    return [dict(row) for row in rows]


def execute_search(
    filters: ParsedFilters,
    fallback_used: bool = False,
    limit: int = 30,
) -> list[SearchResultItem]:
    fts_tokens = _prepare_fts_tokens(filters.keywords)

    if fts_tokens:
        rows = _run_sql_search(filters, " AND ".join(fts_tokens), limit)
        if not rows and len(fts_tokens) > 1:
            rows = _run_sql_search(filters, " OR ".join(fts_tokens), limit)
    else:
        rows = _run_sql_search(filters, None, limit)

    return [
        SearchResultItem(
            id=row["id"],
            name=row["name"],
            path=row["path"],
            extension=row["extension"],
            size_bytes=row["size_bytes"],
            modified_at=row["modified_at"],
            snippet=_format_snippet(row["raw_snippet"], row["content_text"]),
            match_reasons=_build_match_reasons(row, filters, fallback_used),
        )
        for row in rows
    ]
