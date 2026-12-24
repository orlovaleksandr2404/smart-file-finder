import argparse
import os
import time
from datetime import datetime
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent.parent / "demo_files"

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
]

FILES = [
    ("pdf", "dogovor_arendy_ofisa_2026.pdf", "Договор аренды офисного помещения №14",
     "Настоящий договор аренды заключён сроком на 11 месяцев. Арендатор обязуется вносить оплату до 5 числа каждого месяца.", "2026-10-12", 1200),
    ("pdf", "dogovor_postavki_serverov.pdf", "Договор поставки оборудования",
     "Поставщик обязуется передать серверное оборудование и сетевые коммутаторы в течение 20 рабочих дней после предоплаты.", "2026-09-25", 450),
    ("pdf", "akt_vypolnennyh_rabot_oct.pdf", "Акт выполненных работ за октябрь 2026",
     "Работы по настройке базы данных SQLite и разработке интерфейса выполнены в полном объёме. Претензий стороны не имеют.", "2026-10-31", 80),
    ("pdf", "schet_na_oplatu_402.pdf", "Счёт на оплату №402",
     "Оплата за облачный хостинг, резервное копирование и продление домена на четвёртый квартал 2026 года. Итого: 45 000 руб.", "2026-11-05", 40),
    ("pdf", "otchet_marketing_q3_2026.pdf", "Маркетинговый отчёт за 3 квартал 2026",
     "Анализ рекламных кампаний, конверсии сайта и стоимости привлечения клиента. Рост органического трафика составил 28%.", "2026-09-30", 6200),
    ("pdf", "instrukciya_bezopasnost.pdf", "Инструкция по информационной безопасности",
     "Регламент хранения паролей, двухфакторной аутентификации и резервного копирования рабочих проектов в локальной сети.", "2026-04-14", 300),
    ("pdf", "rezume_python_razrabotchik.pdf", "Резюме: Backend-разработчик (Python / FastAPI)",
     "Опыт коммерческой разработки 2 года: FastAPI, PostgreSQL, SQLite FTS5, Docker, Git, интеграция LLM API.", "2026-11-20", 150),
    ("pdf", "spravka_budget_2025.pdf", "Финансовая справка за 2025 год",
     "Итоговые расходы на закупку лицензий ПО, командировки и обслуживание оргтехники за 2025 финансовый год.", "2025-12-18", 900),
    ("pdf", "dogovor_podryada_dizain.pdf", "Договор подряда на дизайн интерфейса",
     "Исполнитель разрабатывает макеты в стиле Spotlight, тёмную тему, систему иконок и адаптивную вёрстку.", "2026-10-03", 2100),

    ("docx", "tz_smart_file_finder.docx", "Техническое задание: Smart File Finder",
     "Локальное десктопное приложение для умного поиска файлов на естественном языке.\nИндексация PDF, DOCX и TXT в SQLite FTS5.\nРазбор запросов через LLM с fallback-режимом.", "2026-11-15", 0),
    ("docx", "protokol_soveshaniya_10_11.docx", "Протокол совещания команды от 10.11.2026",
     "Обсудили API-контракт между фронтендом и бэкендом.\nРешили использовать FastAPI, React, Vite и pywebview.\nСрок сдачи прототипа — декабрь 2026.", "2026-11-10", 0),
    ("docx", "otchet_praktika_mtusi.docx", "Отчёт по производственной практике",
     "Описание архитектуры веб-приложения, тестирование полнотекстового поиска и интеграция системного диалога выбора папок.", "2026-06-22", 250),
    ("docx", "pismo_klientu_arendator.docx", "Деловое письмо по договору аренды",
     "Уважаемые партнёры! Просим согласовать дополнительное соглашение к договору аренды и обновить график платежей.", "2026-10-20", 0),
    ("docx", "plan_reliza_v1.docx", "План релиза версии 1.0",
     "Этап 1: индексатор и БД.\nЭтап 2: UI и фильтры.\nЭтап 3: подключение LLM.\nЭтап 4: сборка и тестирование на demo_files.", "2026-12-01", 0),
    ("docx", "prikaz_otpusk_2026.docx", "Приказ о графике отпусков",
     "Утвердить график ежегодных оплачиваемых отпусков сотрудников отдела разработки на 2026 год.", "2026-01-20", 0),
    ("docx", "smeta_remont_ofisa.docx", "Смета на ремонт переговорной комнаты",
     "Покраска стен, замена освещения, установка шумоизоляции и закупка мебели. Бюджет: 180 000 рублей.", "2026-07-11", 120),
    ("docx", "metodichka_algoritmy.docx", "Методические указания по алгоритмам",
     "Разбор алгоритмов поиска подстроки: Кнут-Моррис-Пратт, Z-функция, Рабин-Карп. Примеры реализации и оценка сложности.", "2025-11-08", 400),

    ("txt", "zametki_poisk.txt",
     "Идеи для умного поиска:\n- Добавить чипсы для min_size_bytes и max_size_bytes\n- Выделять найденные слова тегом mark\n- Показать предупреждение при fallback без AI.", "2026-12-05", 0),
    ("txt", "server_logs_heavy.txt",
     "Архивный лог работы FastAPI сервера и фонового индексатора SQLite за осень 2026 года.", "2026-10-28", 1500),
    ("txt", "server_errors_2025.txt",
     "Журнал ошибок за 2025 год: ECONNREFUSED 127.0.0.1:8000, таймаут LLM API, неверная кодировка CP866 при чтении пути.", "2025-10-14", 50),
    ("txt", "spisok_pokupok_tehnika.txt",
     "Список закупки для стенда: монитор 27 дюймов, SSD NVMe 1 ТБ, сетевой кабель патч-корд 5 м.", "2026-08-03", 0),
    ("txt", "readme_backend_notes.txt",
     "Переменные окружения для бэкенда: LLM_PROVIDER, LLM_API_KEY, LLM_MODEL, DB_PATH. Без ключа включается обычный FTS5-поиск.", "2026-11-28", 0),
    ("txt", "reestr_dogovorov.txt",
     "Реестр действующих договоров:\n1. Аренда офиса — до 09.2027\n2. Поставка серверов — закрыт\n3. Дизайн интерфейса — в работе.", "2026-10-18", 0),
    ("txt", "todo_frontend.txt",
     "Задачи по фронтенду: обновить title в index.html, удалить App.css, проверить индикацию fallback при пустой выдаче.", "2026-12-10", 0),
    ("txt", "arhiv_logov_big.txt",
     "Крупный дамп текстовых логов для проверки фильтра 'больше 5 мб'.", "2026-05-19", 5400),
]

EXTRA_DATES = {
    "dogovor.txt": "2026-10-15",
    "report_2026.docx": "2026-11-12",
}


def find_font() -> str:
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return path
    raise FileNotFoundError(
        "Не найден кириллический TTF-шрифт. Установи его: apt install -y fonts-dejavu-core"
    )


def set_file_date(path: Path, date_str: str) -> None:
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    ts = time.mktime(dt.timetuple())
    os.utime(path, (ts, ts))


def apply_dates_only() -> None:
    date_map: dict[str, str] = {}
    for item in FILES:
        fname = item[1]
        date_str = item[-2]
        date_map[fname] = date_str
    date_map.update(EXTRA_DATES)

    updated = 0
    for fname, date_str in date_map.items():
        path = OUT_DIR / fname
        if path.exists():
            set_file_date(path, date_str)
            updated += 1

    print(f"Даты восстановлены для {updated} файлов в {OUT_DIR}")


def make_pdf(filename: str, title: str, body: str, date_str: str, pad_kb: int = 0, font_path: str = "") -> None:
    from fpdf import FPDF

    path = OUT_DIR / filename
    pdf = FPDF()
    pdf.add_page()
    pdf.add_font("UniFont", "", font_path)
    pdf.set_font("UniFont", size=14)
    pdf.multi_cell(0, 8, text=title)
    pdf.ln(4)
    pdf.set_font("UniFont", size=11)
    pdf.multi_cell(0, 6, text=body)

    if pad_kb > 0:
        pdf.embed_file(
            bytes=b"\x00" * (pad_kb * 1024),
            basename="pad.bin",
            compress=False,
        )

    pdf.output(str(path))
    set_file_date(path, date_str)


def make_docx(filename: str, title: str, body: str, date_str: str, pad_kb: int = 0) -> None:
    from docx import Document

    path = OUT_DIR / filename
    doc = Document()
    doc.add_heading(title, level=1)
    for paragraph in body.split("\n"):
        if paragraph.strip():
            doc.add_paragraph(paragraph.strip())
    if pad_kb > 0:
        chunk = "Приложение с архивными данными и логами для проверки фильтра размера. " * 20
        repeats = max(1, (pad_kb * 1024) // len(chunk.encode("utf-8")))
        doc.add_paragraph(chunk * min(repeats, 80))
    doc.save(str(path))
    set_file_date(path, date_str)


def make_txt(filename: str, body: str, date_str: str, pad_kb: int = 0) -> None:
    path = OUT_DIR / filename
    text = body
    if pad_kb > 0:
        block = "\n[LOG] Запись мониторинга системы: статус OK, задержки в норме."
        needed = pad_kb * 1024
        text += block * (needed // len(block.encode("utf-8")))
    path.write_text(text, encoding="utf-8")
    set_file_date(path, date_str)


def generate_all() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    font_path = find_font()

    for item in FILES:
        kind = item[0]
        if kind == "pdf":
            _, fname, title, body, dt, pad = item
            make_pdf(fname, title, body, dt, pad, font_path)
        elif kind == "docx":
            _, fname, title, body, dt, pad = item
            make_docx(fname, title, body, dt, pad)
        elif kind == "txt":
            _, fname, body, dt, pad = item
            make_txt(fname, body, dt, pad)

    print(f"Готово! Создано файлов: {len(FILES)} в папке {OUT_DIR}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Генератор демо-файлов Smart File Finder")
    parser.add_argument(
        "--dates-only",
        action="store_true",
        help="Только восстановить даты изменения (mtime) существующих файлов без перегенерации",
    )
    args = parser.parse_args()

    if args.dates_only:
        apply_dates_only()
    else:
        generate_all()


if __name__ == "__main__":
    main()