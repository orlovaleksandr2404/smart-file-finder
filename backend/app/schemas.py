from typing import Annotated, Literal
from pydantic import BaseModel, Field, StringConstraints


class FolderItem(BaseModel):
    id: int
    path: str
    files_count: int
    last_indexed_at: str | None = None


class FoldersResponse(BaseModel):
    folders: list[FolderItem]
    total_files: int


class FolderPickRequest(BaseModel):
    path: str | None = None


class RebuildResponse(BaseModel):
    status: Literal["ok", "error"]
    indexed_files: int
    skipped_files: int
    duration_ms: int


class SearchRequest(BaseModel):
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)] = Field(
        examples=["pdf договор аренды за осень меньше 5 мб"]
    )


class ParsedFilters(BaseModel):
    extensions: list[str] = Field(default_factory=list)
    date_from: str | None = None
    date_to: str | None = None
    min_size_bytes: int | None = None
    max_size_bytes: int | None = None
    keywords: list[str] = Field(default_factory=list)
    related_keywords: list[str] = Field(default_factory=list)


class SearchResultItem(BaseModel):
    id: int
    name: str
    path: str
    extension: str
    size_bytes: int
    modified_at: str
    snippet: str
    match_reasons: list[str]


class SearchResponse(BaseModel):
    query: str
    fallback_used: bool = False
    parsed_filters: ParsedFilters
    results: list[SearchResultItem]


class OpenFileRequest(BaseModel):
    path: str
    mode: Literal["file", "folder"] = "file"


class OpenFileResponse(BaseModel):
    status: Literal["ok", "error"]
    message: str
