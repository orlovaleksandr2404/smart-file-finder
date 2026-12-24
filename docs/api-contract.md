# API Contract — Smart File Finder

Base URL (dev): `http://127.0.0.1:8000` (фронтенд проксирует `/api` через Vite).
Интерактивная документация Swagger доступна по адресу `/docs`.

---

## 1. Проверка состояния

### `GET /api/health`

Ответ `200 OK`:
```json
{
  "status": "ok"
}
```

---

## 2. Управление папками и индексацией

### `GET /api/folders`
Возвращает список отслеживаемых папок и общее количество проиндексированных файлов.

Ответ `200 OK`:
```json
{
  "folders": [
    {
      "id": 1,
      "path": "/root/smart-file-finder/demo_files",
      "files_count": 27,
      "last_indexed_at": "2026-12-24T12:30:00"
    }
  ],
  "total_files": 27
}
```

### `POST /api/folders/pick`
Добавляет папку и сразу рекурсивно индексирует её содержимое (включая вложенные папки; извлечение текста для `.txt`, `.pdf`, `.docx`, `.pptx`). Если `path` не передан (или `null`), открывается системный диалог выбора папки.

Запрос (опционально):
```json
{
  "path": "/root/smart-file-finder/demo_files"
}
```

Ответ `200 OK`:
```json
{
  "id": 1,
  "path": "/root/smart-file-finder/demo_files",
  "files_count": 27,
  "last_indexed_at": "2026-12-24T12:30:00"
}
```

Ошибки: `400 Bad Request` — выбор отменён пользователем или папка не существует.

### `DELETE /api/folders/{folder_id}`
Удаляет папку из списка по `id` и каскадно очищает связанные файлы из SQLite и FTS5.

Ответ `200 OK`:
```json
{
  "status": "ok",
  "deleted_id": 1
}
```

Также поддерживается `DELETE /api/folders?path=<путь>` для удаления по пути.
Ошибки: `404 Not Found` — папка не найдена.

### `POST /api/index/rebuild`
Запускает переиндексацию всех добавленных папок. Параметр `?force=true` принудительно перечитывает все файлы, даже если их размер и дата изменения не менялись.

Ответ `200 OK`:
```json
{
  "status": "ok",
  "indexed_files": 27,
  "skipped_files": 0,
  "duration_ms": 185
}
```

---

## 3. Умный поиск

### `POST /api/search`
Преобразует запрос на естественном языке в структурированные фильтры и семантические синонимы через OpenAI-совместимый LLM API (по умолчанию Google AI Studio / `gemini-3.5-flash-lite`) и выполняет трёхступенчатый поиск по SQLite + FTS5 (имя файла, текст, путь папки).

Запрос:
```json
{
  "query": "найди pdf договор аренды за осень меньше 5 мб"
}
```

Ответ `200 OK`:
```json
{
  "query": "найди pdf договор аренды за осень меньше 5 мб",
  "fallback_used": false,
  "parsed_filters": {
    "extensions": ["pdf"],
    "date_from": "2026-09-01",
    "date_to": "2026-11-30",
    "min_size_bytes": null,
    "max_size_bytes": 5242880,
    "keywords": ["договор", "аренда"],
    "related_keywords": ["контракт", "соглашение", "помещение"]
  },
  "results": [
    {
      "id": 1,
      "name": "dogovor_arendy_ofisa_2026.pdf",
      "path": "/root/smart-file-finder/demo_files/dogovor_arendy_ofisa_2026.pdf",
      "extension": "pdf",
      "size_bytes": 1241782,
      "modified_at": "2026-10-12T00:00:00",
      "snippet": "...настоящий <mark>договор</mark> <mark>аренды</mark> заключен сроком на 11 месяцев...",
      "match_reasons": [
        "Тип файла: PDF",
        "Изменён в период 2026-09-01 — 2026-11-30",
        "Размер подходит (1.2 МБ)",
        "Найдено в тексте: договор, аренда"
      ]
    }
  ]
}
```

Ошибки:
- `400 Bad Request` — запрос не содержит букв или цифр.
- `422 Unprocessable Entity` — пустой или состоящий только из пробелов `query`.

Примечания для фронтенда:
- `fallback_used: true` означает, что LLM была недоступна или вернула некорректный JSON, поэтому выполнен резервный полнотекстовый поиск.
- `related_keywords` используется бэкендом для расширения поиска по смыслу, если по точным `keywords` совпадений нет.
- Пустые массивы фильтров приходят как `[]`, незаданные границы дат и размеров — как `null`.

---

## 4. Открытие файлов

### `POST /api/files/open`
Открывает файл программой по умолчанию (`mode: "file"`) либо содержащую его папку в файловом менеджере (`mode: "folder"`). Поддерживает WSL → Windows Проводник, Windows, macOS и Linux.

Запрос:
```json
{
  "path": "/root/smart-file-finder/demo_files/dogovor_arendy_ofisa_2026.pdf",
  "mode": "file"
}
```

Ответ `200 OK`:
```json
{
  "status": "ok",
  "message": "Файл открыт в Windows"
}
```

Ошибки:
- `403 Forbidden` — путь находится вне проиндексированных папок.
- `404 Not Found` — файл или папка не существуют.
