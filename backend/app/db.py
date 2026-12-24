import os
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
_raw_db_path = Path(os.getenv("DB_PATH", "data/index.db"))
DB_PATH = _raw_db_path if _raw_db_path.is_absolute() else (BASE_DIR / _raw_db_path)


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS folders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                path TEXT NOT NULL UNIQUE,
                added_at TEXT NOT NULL DEFAULT (datetime('now')),
                last_indexed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                folder_id INTEGER NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                path TEXT NOT NULL UNIQUE,
                extension TEXT NOT NULL,
                size_bytes INTEGER NOT NULL,
                modified_at TEXT NOT NULL,
                content_text TEXT NOT NULL DEFAULT '',
                indexed_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_files_extension ON files(extension);
            CREATE INDEX IF NOT EXISTS idx_files_modified_at ON files(modified_at);
            CREATE INDEX IF NOT EXISTS idx_files_size_bytes ON files(size_bytes);

            CREATE VIRTUAL TABLE IF NOT EXISTS files_fts USING fts5(
                name,
                content_text,
                path,
                content='files',
                content_rowid='id',
                tokenize='unicode61'
            );

            CREATE TRIGGER IF NOT EXISTS files_ai AFTER INSERT ON files BEGIN
                INSERT INTO files_fts(rowid, name, content_text, path)
                VALUES (new.id, new.name, new.content_text, new.path);
            END;

            CREATE TRIGGER IF NOT EXISTS files_ad AFTER DELETE ON files BEGIN
                INSERT INTO files_fts(files_fts, rowid, name, content_text, path)
                VALUES ('delete', old.id, old.name, old.content_text, old.path);
            END;

            CREATE TRIGGER IF NOT EXISTS files_au AFTER UPDATE ON files BEGIN
                INSERT INTO files_fts(files_fts, rowid, name, content_text, path)
                VALUES ('delete', old.id, old.name, old.content_text, old.path);
                INSERT INTO files_fts(rowid, name, content_text, path)
                VALUES (new.id, new.name, new.content_text, new.path);
            END;
            """
        )
