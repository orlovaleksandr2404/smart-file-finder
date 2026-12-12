import json
import logging
import os
import re
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from app.schemas import ParsedFilters

logger = logging.getLogger(__name__)

ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"
load_dotenv(ROOT_ENV)
load_dotenv()

STOP_WORDS = {
    "найди", "найти", "покажи", "показать", "поиск", "ищи", "все", "всё",
    "файл", "файлы", "файлов", "документ", "документы", "документов",
    "где", "про", "для", "или", "без", "под", "над", "при", "как", "что",
    "это", "этот", "эта", "эти", "мой", "мои", "наш", "год", "года", "году",
    "месяц", "неделю", "день", "размер", "размером", "больше", "меньше",
}

KNOWN_EXTENSIONS = {
    "pdf", "docx", "doc", "txt", "xlsx", "xls", "pptx", "csv", "md",
    "jpg", "jpeg", "png", "zip", "rar", "py", "js", "ts", "json",
}

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _build_system_prompt(today: date) -> str:
    return f"""Ты парсер поисковых запросов для локальной утилиты поиска файлов.
Текущая дата: {today.isoformat()} (год: {today.year}, месяц: {today.month}, день: {today.day}).

Преобразуй запрос пользователя на естественном языке в СТРОГИЙ JSON без пояснений и без markdown.
Схема JSON:
{{
  "extensions": ["pdf"],
  "date_from": "YYYY-MM-DD" или null,
  "date_to": "YYYY-MM-DD" или null,
  "min_size_bytes": число или null,
  "max_size_bytes": число или null,
  "keywords": ["слово1", "слово2"]
}}

Правила:
1. extensions: список расширений в нижнем регистре БЕЗ точки (например "ворд"/"word" -> ["docx", "doc"], "пдф" -> ["pdf"], "текстовый" -> ["txt"], "таблица"/"excel" -> ["xlsx", "xls", "csv"]). Если тип файла не указан — пустой список [].
2. date_from / date_to: вычисляй относительно текущей даты {today.isoformat()} в формате YYYY-MM-DD. Примеры: "вчера", "за прошлую неделю", "за осень", "в 2025 году". Если период не указан — null.
3. min_size_bytes / max_size_bytes: переводи в байты (1 КБ = 1024, 1 МБ = 1048576, 1 ГБ = 1073741824). Если размер не указан — null.
4. keywords: только значимые слова для поиска в имени или тексте файла, желательно в начальной форме (леммы) или основе. НЕ включай туда слова-команды ("найди", "файл", "документ"), названия типов файлов ("pdf", "ворд"), даты и размеры. Если кроме фильтров слов нет — [].
5. Верни ТОЛЬКО валидный JSON-объект."""


def _extract_json_object(raw_text: str) -> dict:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("JSON object not found in LLM response")

    return json.loads(cleaned[start : end + 1])


def _normalize_filters(raw: dict) -> ParsedFilters:
    raw_exts = raw.get("extensions") or []
    extensions: list[str] = []
    if isinstance(raw_exts, list):
        for ext in raw_exts:
            if isinstance(ext, str):
                clean_ext = ext.strip().lower().lstrip(".")
                if clean_ext and clean_ext not in extensions:
                    extensions.append(clean_ext)

    def _clean_date(val: object) -> str | None:
        if isinstance(val, str) and ISO_DATE_RE.match(val.strip()):
            return val.strip()
        return None

    def _clean_int(val: object) -> int | None:
        if isinstance(val, bool) or val is None:
            return None
        try:
            num = int(float(val))
            return num if num >= 0 else None
        except (TypeError, ValueError):
            return None

    raw_keywords = raw.get("keywords") or []
    keywords: list[str] = []
    if isinstance(raw_keywords, list):
        for kw in raw_keywords:
            if isinstance(kw, str):
                word = kw.strip().lower()
                if len(word) >= 2 and word not in keywords:
                    keywords.append(word)

    return ParsedFilters(
        extensions=extensions,
        date_from=_clean_date(raw.get("date_from")),
        date_to=_clean_date(raw.get("date_to")),
        min_size_bytes=_clean_int(raw.get("min_size_bytes")),
        max_size_bytes=_clean_int(raw.get("max_size_bytes")),
        keywords=keywords,
    )


def build_fallback_filters(query: str) -> ParsedFilters:
    tokens = re.findall(r"[а-яёa-z0-9_-]+", query.lower())
    extensions: list[str] = []
    keywords: list[str] = []

    for token in tokens:
        if token in KNOWN_EXTENSIONS and token not in extensions:
            extensions.append(token)
        elif len(token) >= 2 and token not in STOP_WORDS and token not in keywords:
            keywords.append(token)

    return ParsedFilters(extensions=extensions, keywords=keywords)


def parse_query_to_filters(query: str) -> tuple[ParsedFilters, bool]:
    api_key = (
        os.getenv("LLM_API_KEY") or os.getenv("OPENROUTER_API_KEY") or ""
    ).strip()
    if not api_key or api_key in {"your_api_key_here", "sk-or-v1-your_key_here"}:
        logger.warning("LLM_API_KEY не задан — используется fallback-поиск.")
        return build_fallback_filters(query), True

    model = (
        os.getenv("LLM_MODEL")
        or os.getenv("OPENROUTER_MODEL")
        or "gemini-3.5-flash-lite"
    ).strip()
    base_url = (
        os.getenv("LLM_BASE_URL")
        or os.getenv("OPENROUTER_BASE_URL")
        or "https://generativelanguage.googleapis.com/v1beta/openai/"
    ).strip()

    client = OpenAI(
        api_key=api_key,
        base_url=base_url,
        timeout=20.0,
    )

    try:
        response = client.chat.completions.create(
            model=model,
            temperature=0.0,
            messages=[
                {"role": "system", "content": _build_system_prompt(date.today())},
                {"role": "user", "content": query},
            ],
        )
        content = response.choices[0].message.content or ""
        parsed_dict = _extract_json_object(content)
        filters = _normalize_filters(parsed_dict)

        if (
            not filters.extensions
            and not filters.date_from
            and not filters.date_to
            and filters.min_size_bytes is None
            and filters.max_size_bytes is None
            and not filters.keywords
        ):
            return build_fallback_filters(query), True

        return filters, False
    except Exception as exc:
        logger.warning("Ошибка LLM API (%s) — переключение на fallback.", exc)
        return build_fallback_filters(query), True
