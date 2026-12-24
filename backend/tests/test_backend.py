import os
import tempfile
import time
import unittest
import zipfile
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from docx import Document
from fastapi import HTTPException
from pydantic import ValidationError

from app import db
from app.main import (
    delete_folder,
    delete_folder_by_path,
    health_check,
    list_folders,
    open_file,
    pick_folder,
    rebuild_index,
    search_files,
)
from app.schemas import FolderPickRequest, OpenFileRequest, ParsedFilters, SearchRequest
from app.services.llm_parser import (
    _extract_json_object,
    _normalize_filters,
    build_fallback_filters,
    parse_query_to_filters,
)
from app.services.parsers import extract_text
from app.services.search_engine import execute_search


def _set_mtime(path: Path, date_str: str) -> None:
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    ts = time.mktime(dt.timetuple())
    os.utime(path, (ts, ts))


class TestParsersAndLlm(unittest.TestCase):
    def test_txt_encodings_and_yo_normalization(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            utf8_file = tmp_path / "utf8.txt"
            utf8_file.write_text("Квартальный отчёт за 2026 год", encoding="utf-8")
            self.assertEqual(extract_text(utf8_file, "txt"), "Квартальный отчет за 2026 год")

            cp1251_file = tmp_path / "cp1251.txt"
            cp1251_file.write_bytes("Договор аренды помещения".encode("cp1251"))
            self.assertEqual(extract_text(cp1251_file, "txt"), "Договор аренды помещения")

    def test_broken_and_unsupported_files_do_not_crash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            broken_pdf = tmp_path / "broken.pdf"
            broken_pdf.write_bytes(b"not a real pdf")
            self.assertEqual(extract_text(broken_pdf, "pdf"), "")

            img_file = tmp_path / "photo.png"
            img_file.write_bytes(b"\x89PNG")
            self.assertEqual(extract_text(img_file, "png"), "")

    def test_extract_json_with_markdown_fences(self) -> None:
        raw = '```json\n{"extensions": [".PDF", "docx"], "date_from": "2026-09-01", "date_to": "bad-date", "max_size_bytes": 5242880, "keywords": ["Договор", "а"]}\n```'
        parsed = _extract_json_object(raw)
        filters = _normalize_filters(parsed)

        self.assertEqual(filters.extensions, ["pdf", "docx"])
        self.assertEqual(filters.date_from, "2026-09-01")
        self.assertIsNone(filters.date_to)
        self.assertEqual(filters.max_size_bytes, 5242880)
        self.assertEqual(filters.keywords, ["договор"])

    def test_fallback_without_api_key(self) -> None:
        with patch.dict(os.environ, {"LLM_API_KEY": "", "OPENROUTER_API_KEY": ""}, clear=False):
            filters, fallback_used = parse_query_to_filters("найди pdf договор аренды")

        self.assertTrue(fallback_used)
        self.assertEqual(filters.extensions, ["pdf"])
        self.assertEqual(filters.keywords, ["договор", "аренды"])

    def test_build_fallback_filters_strips_stop_words(self) -> None:
        filters = build_fallback_filters("покажи все файлы про бюджет txt")
        self.assertEqual(filters.extensions, ["txt"])
        self.assertEqual(filters.keywords, ["бюджет"])

    def test_search_request_rejects_blank_query(self) -> None:
        with self.assertRaises(ValidationError):
            SearchRequest(query="   ")

        req = SearchRequest(query="  договор аренды  ")
        self.assertEqual(req.query, "договор аренды")

    def test_pptx_text_extraction_and_yo_normalization(self) -> None:
        slide_xml = (
            '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
            'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            "<p:cSld><p:spTree><p:sp><p:txBody><a:p><a:r>"
            "<a:t>Взаимные блокировки и отчёт</a:t>"
            "</a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld></p:sld>"
        )
        with tempfile.TemporaryDirectory() as tmp:
            pptx_file = Path(tmp) / "lecture.pptx"
            with zipfile.ZipFile(pptx_file, "w") as zf:
                zf.writestr("ppt/slides/slide1.xml", slide_xml)

            self.assertEqual(
                extract_text(pptx_file, "pptx"),
                "Взаимные блокировки и отчет",
            )

    def test_normalize_filters_related_keywords_strips_stop_words(self) -> None:
        filters = _normalize_filters(
            {
                "keywords": ["дедлок"],
                "related_keywords": ["документ", "дедлок", "блокировка", "файл"],
            }
        )
        self.assertEqual(filters.keywords, ["дедлок"])
        self.assertEqual(filters.related_keywords, ["блокировка"])


class TestIndexSearchAndApi(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp_dir.name)
        self.docs_dir = self.root / "docs"
        self.docs_dir.mkdir()

        self.orig_db_path = db.DB_PATH
        db.DB_PATH = self.root / "test_index.db"
        db.init_db()

        # Тестовые файлы с разными форматами, датами и размерами
        self.txt_file = self.docs_dir / "dogovor_2026.txt"
        self.txt_file.write_text("Договор аренды офиса на 11 месяцев.", encoding="utf-8")
        _set_mtime(self.txt_file, "2026-10-15")

        self.big_txt = self.docs_dir / "big_log.txt"
        self.big_txt.write_text("Лог сервера " + ("A" * 60_000), encoding="utf-8")
        _set_mtime(self.big_txt, "2025-05-10")

        self.docx_file = self.docs_dir / "report_2026.docx"
        doc = Document()
        doc.add_paragraph("Квартальный финансовый отчёт за осень 2026 года.")
        doc.save(str(self.docx_file))
        _set_mtime(self.docx_file, "2026-11-02")

        # Файл вне отслеживаемой папки — для проверки 403
        self.outside_file = self.root / "secret.txt"
        self.outside_file.write_text("секрет", encoding="utf-8")

    def tearDown(self) -> None:
        db.DB_PATH = self.orig_db_path
        self.tmp_dir.cleanup()

    def test_full_backend_flow(self) -> None:
        # 1. Health
        self.assertEqual(health_check(), {"status": "ok"})

        # 2. Добавление папки и индексация
        folder = pick_folder(FolderPickRequest(path=str(self.docs_dir)))
        self.assertEqual(folder.files_count, 3)
        self.assertIsNotNone(folder.last_indexed_at)
        self.assertIn("T", folder.last_indexed_at)

        folders_resp = list_folders()
        self.assertEqual(folders_resp.total_files, 3)

        # 3. Поиск с фильтрами по типу, дате и размеру
        res_autumn = execute_search(
            ParsedFilters(
                extensions=["txt"],
                date_from="2026-09-01",
                date_to="2026-11-30",
                max_size_bytes=5000,
                keywords=["договор"],
            )
        )
        self.assertEqual([r.name for r in res_autumn], ["dogovor_2026.txt"])
        self.assertIn("<mark>", res_autumn[0].snippet)

        # 4. Фильтр min_size_bytes
        res_big = execute_search(ParsedFilters(min_size_bytes=50_000))
        self.assertEqual([r.name for r in res_big], ["big_log.txt"])

        # 5. Нормализация ё/е в DOCX + подсветка
        res_yo = execute_search(ParsedFilters(keywords=["отчет"]))
        self.assertEqual([r.name for r in res_yo], ["report_2026.docx"])
        self.assertIn("<mark>отчет</mark>", res_yo[0].snippet)

        # 6. Мягкий переход AND -> OR, если одно из слов не встретилось
        res_or = execute_search(ParsedFilters(keywords=["договор", "несуществующееслово"]))
        self.assertEqual([r.name for r in res_or], ["dogovor_2026.txt"])

        # 7. Эндпоинт /api/search в fallback-режиме (без реального вызова LLM)
        with patch.dict(os.environ, {"LLM_API_KEY": "", "OPENROUTER_API_KEY": ""}, clear=False):
            search_resp = search_files(SearchRequest(query="найди договор аренды"))
        self.assertTrue(search_resp.fallback_used)
        self.assertEqual([r.name for r in search_resp.results], ["dogovor_2026.txt"])
        self.assertIn("Резервный поиск (без AI)", search_resp.results[0].match_reasons)

        # 8. Принудительная переиндексация
        rebuilt = rebuild_index(force=True)
        self.assertEqual(rebuilt.status, "ok")
        self.assertEqual(rebuilt.indexed_files, 3)

        # 9. Безопасность /api/files/open: 403 вне индекса и 404 на несуществующий файл
        with self.assertRaises(HTTPException) as ctx_403:
            open_file(OpenFileRequest(path=str(self.outside_file), mode="file"))
        self.assertEqual(ctx_403.exception.status_code, 403)

        with self.assertRaises(HTTPException) as ctx_404:
            open_file(OpenFileRequest(path=str(self.docs_dir / "missing.pdf"), mode="file"))
        self.assertEqual(ctx_404.exception.status_code, 404)

        # 10. Удаление папки и каскадная очистка files + files_fts
        deleted = delete_folder(folder.id)
        self.assertEqual(deleted["deleted_id"], folder.id)
        self.assertEqual(list_folders().total_files, 0)

        with db.get_connection() as conn:
            fts_count = conn.execute("SELECT COUNT(*) FROM files_fts").fetchone()[0]
        self.assertEqual(fts_count, 0)

    def test_search_by_path_related_keywords_and_date_relaxation(self) -> None:
        lectures_dir = self.docs_dir / "Лекции"
        lectures_dir.mkdir()
        lecture_file = lectures_dir / "2_1_processy.txt"
        lecture_file.write_text("Взаимные блокировки и синхронизация потоков.", encoding="utf-8")
        _set_mtime(lecture_file, "2026-10-18")

        pick_folder(FolderPickRequest(path=str(self.docs_dir)))

        res_path = execute_search(ParsedFilters(keywords=["лекция"]))
        self.assertEqual([r.name for r in res_path], ["2_1_processy.txt"])
        self.assertIn("В пути к файлу: лекция", res_path[0].match_reasons)

        res_rel = execute_search(
            ParsedFilters(keywords=["дедлок"], related_keywords=["блокировка"])
        )
        self.assertEqual([r.name for r in res_rel], ["2_1_processy.txt"])
        self.assertTrue(any("По смыслу:" in r for r in res_rel[0].match_reasons))

        res_date = execute_search(
            ParsedFilters(
                date_from="2026-10-18",
                date_to="2026-10-18",
                keywords=["абракадабра"],
            )
        )
        self.assertEqual([r.name for r in res_date], ["2_1_processy.txt"])
        self.assertIn(
            "Показано по фильтрам (точные слова не встретились)",
            res_date[0].match_reasons,
        )

    def test_delete_folder_by_path_and_404(self) -> None:
        folder = pick_folder(FolderPickRequest(path=str(self.docs_dir)))
        res = delete_folder_by_path(path=folder.path)
        self.assertEqual(res["status"], "ok")

        with self.assertRaises(HTTPException) as ctx:
            delete_folder(folder.id)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_search_rejects_punctuation_only_query(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            search_files(SearchRequest(query="..."))
        self.assertEqual(ctx.exception.status_code, 400)

if __name__ == "__main__":
    unittest.main()
