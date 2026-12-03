import sqlite3
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.db import get_connection, init_db
from app.schemas import (
    FolderItem,
    FolderPickRequest,
    FoldersResponse,
    OpenFileRequest,
    OpenFileResponse,
    ParsedFilters,
    RebuildResponse,
    SearchRequest,
    SearchResponse,
    SearchResultItem,
)
from app.services.folder_picker import open_native_folder_dialog, validate_folder_path
from app.services.indexer import index_folder, rebuild_all_folders


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="File Spotlight API",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
    return {"status": "ok"}


@app.get("/api/folders", response_model=FoldersResponse)
def list_folders():
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                f.id,
                f.path,
                f.last_indexed_at,
                COUNT(fl.id) AS files_count
            FROM folders f
            LEFT JOIN files fl ON fl.folder_id = f.id
            GROUP BY f.id
            ORDER BY f.id DESC
            """
        ).fetchall()

    folders = [
        FolderItem(
            id=row["id"],
            path=row["path"],
            files_count=row["files_count"],
            last_indexed_at=row["last_indexed_at"],
        )
        for row in rows
    ]
    return FoldersResponse(
        folders=folders,
        total_files=sum(item.files_count for item in folders),
    )


@app.post("/api/folders/pick", response_model=FolderItem)
def pick_folder(payload: FolderPickRequest | None = None):
    raw_path = payload.path if (payload and payload.path) else None

    if not raw_path:
        try:
            raw_path = open_native_folder_dialog()
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Не удалось открыть системный диалог выбора папки: {exc}",
            )
        if not raw_path:
            raise HTTPException(
                status_code=400,
                detail="Выбор папки отменён пользователем",
            )

    try:
        normalized_path = validate_folder_path(raw_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    with get_connection() as conn:
        try:
            cursor = conn.execute(
                "INSERT INTO folders (path) VALUES (?)",
                (normalized_path,),
            )
            folder_id = cursor.lastrowid
        except sqlite3.IntegrityError:
            row = conn.execute(
                "SELECT id FROM folders WHERE path = ?",
                (normalized_path,),
            ).fetchone()
            folder_id = row["id"]

    indexed_files, _ = index_folder(folder_id, normalized_path)

    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, path, last_indexed_at FROM folders WHERE id = ?",
            (folder_id,),
        ).fetchone()

    return FolderItem(
        id=row["id"],
        path=row["path"],
        files_count=indexed_files,
        last_indexed_at=row["last_indexed_at"],
    )


@app.delete("/api/folders/{folder_id}")
def delete_folder(folder_id: int):
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM folders WHERE id = ?", (folder_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Папка не найдена")
    return {"status": "ok", "deleted_id": folder_id}


@app.post("/api/index/rebuild", response_model=RebuildResponse)
def rebuild_index():
    result = rebuild_all_folders()
    return RebuildResponse(**result)


@app.post("/api/search", response_model=SearchResponse)
def search_files(payload: SearchRequest):
    # Заглушка
    return SearchResponse(
        query=payload.query,
        fallback_used=False,
        parsed_filters=ParsedFilters(
            extensions=["pdf", "docx"],
            date_from="2026-10-01",
            date_to="2026-12-03",
            max_size_bytes=5_242_880,
            keywords=["договор", "аренда"],
        ),
        results=[
            SearchResultItem(
                id=1,
                name="dogovor_arendy_2026.pdf",
                path="/demo_files/docs/dogovor_arendy_2026.pdf",
                extension="pdf",
                size_bytes=1_420_500,
                modified_at="2026-10-18T14:20:00",
                snippet="...настоящий <mark>договор</mark> <mark>аренды</mark> помещения заключен сроком на 11 месяцев...",
                match_reasons=[
                    "Тип файла: PDF",
                    "Изменен в заданный период",
                    "Найдено в тексте: договор, аренда",
                ],
            )
        ],
    )


@app.post("/api/files/open", response_model=OpenFileResponse)
def open_file(payload: OpenFileRequest):
    # Заглушка до этапа 4 (открытие файла/папки в ОС)
    return OpenFileResponse(
        status="ok",
        message=f"[STUB] Запрос на открытие ({payload.mode}): {payload.path}",
    )
