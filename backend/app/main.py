import re
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
load_dotenv()

from app.db import get_connection, init_db
from app.schemas import (
    FolderItem,
    FolderPickRequest,
    FoldersResponse,
    OpenFileRequest,
    OpenFileResponse,
    RebuildResponse,
    SearchRequest,
    SearchResponse,
)
from app.services.file_opener import open_path_in_os
from app.services.folder_picker import open_native_folder_dialog, validate_folder_path
from app.services.indexer import index_folder, rebuild_all_folders
from app.services.llm_parser import parse_query_to_filters
from app.services.search_engine import execute_search

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Smart File Finder API",
    version="0.4.0",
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


@app.delete("/api/folders")
def delete_folder_by_path(path: str = Query(..., min_length=1)):
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM folders WHERE path = ?", (path,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Папка не найдена")
    return {"status": "ok", "deleted_path": path}


@app.delete("/api/folders/{folder_id}")
def delete_folder(folder_id: int):
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM folders WHERE id = ?", (folder_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Папка не найдена")
    return {"status": "ok", "deleted_id": folder_id}


@app.post("/api/index/rebuild", response_model=RebuildResponse)
def rebuild_index(force: bool = Query(default=False)):
    result = rebuild_all_folders(force=force)
    return RebuildResponse(**result)


@app.post("/api/search", response_model=SearchResponse)
def search_files(payload: SearchRequest):
    if not re.search(r"[а-яёa-z0-9]", payload.query, re.IGNORECASE):
        raise HTTPException(
            status_code=400,
            detail="Введите осмысленный запрос (нужна хотя бы одна буква или цифра)",
        )

    parsed_filters, fallback_used = parse_query_to_filters(payload.query)
    results = execute_search(parsed_filters, fallback_used=fallback_used)
    return SearchResponse(
        query=payload.query,
        fallback_used=fallback_used,
        parsed_filters=parsed_filters,
        results=results,
    )

@app.post("/api/files/open", response_model=OpenFileResponse)
def open_file(payload: OpenFileRequest):
    try:
        message = open_path_in_os(payload.path, payload.mode)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Не удалось открыть объект в ОС: {exc}",
        )

    return OpenFileResponse(status="ok", message=message)

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
