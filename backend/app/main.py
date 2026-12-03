from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db import init_db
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


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="File Search API",
    version="0.1.0",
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
    return FoldersResponse(
        folders=[
            FolderItem(
                id=1,
                path="/demo_files/docs",
                files_count=12,
                last_indexed_at="2026-12-03T08:00:00",
            )
        ],
        total_files=12,
    )


@app.post("/api/folders/pick", response_model=FolderItem)
def pick_folder(payload: FolderPickRequest | None = None):
    chosen_path = payload.path if (payload and payload.path) else "/demo_files/selected_stub"
    return FolderItem(
        id=2,
        path=chosen_path,
        files_count=0,
        last_indexed_at=None,
    )


@app.post("/api/index/rebuild", response_model=RebuildResponse)
def rebuild_index():
    return RebuildResponse(
        status="ok",
        indexed_files=12,
        skipped_files=1,
        duration_ms=240,
    )


@app.post("/api/search", response_model=SearchResponse)
def search_files(payload: SearchRequest):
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
    return OpenFileResponse(
        status="ok",
        message=f"[STUB] Запрос на открытие ({payload.mode}): {payload.path}",
    )
