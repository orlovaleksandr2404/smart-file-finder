import os
import time
from datetime import datetime
from pathlib import Path

from app.db import get_connection
from app.services.parsers import extract_text

IGNORED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".idea",
    ".vscode",
}


def index_folder(folder_id: int, folder_path: str, force: bool = False) -> tuple[int, int]:
    root = Path(folder_path)
    if not root.exists() or not root.is_dir():
        return 0, 0

    indexed_count = 0
    skipped_count = 0
    seen_paths: set[str] = set()

    with get_connection() as conn:
        existing_rows = conn.execute(
            "SELECT id, path, size_bytes, modified_at FROM files WHERE folder_id = ?",
            (folder_id,),
        ).fetchall()
        existing_map = {
            row["path"]: (row["id"], row["size_bytes"], row["modified_at"])
            for row in existing_rows
        }

        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [
                d for d in dirnames if d not in IGNORED_DIRS and not d.startswith(".")
            ]

            for filename in filenames:
                if filename.startswith(".") or filename.startswith("~$"):
                    continue

                file_path = Path(dirpath) / filename
                try:
                    stat = file_path.stat()
                except OSError:
                    skipped_count += 1
                    continue

                str_path = str(file_path.resolve())
                seen_paths.add(str_path)

                size_bytes = stat.st_size
                modified_at = datetime.fromtimestamp(stat.st_mtime).isoformat(
                    timespec="seconds"
                )
                extension = file_path.suffix.lstrip(".").lower()

                existing = existing_map.get(str_path)
                if (
                    not force
                    and existing
                    and existing[1] == size_bytes
                    and existing[2] == modified_at
                ):
                    indexed_count += 1
                    continue

                content_text = extract_text(file_path, extension)

                if existing:
                    conn.execute(
                        """
                        UPDATE files
                        SET name = ?, extension = ?, size_bytes = ?,
                            modified_at = ?, content_text = ?, indexed_at = datetime('now')
                        WHERE id = ?
                        """,
                        (
                            filename,
                            extension,
                            size_bytes,
                            modified_at,
                            content_text,
                            existing[0],
                        ),
                    )
                else:
                    conn.execute(
                        """
                        INSERT INTO files (
                            folder_id, name, path, extension,
                            size_bytes, modified_at, content_text
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(path) DO UPDATE SET
                            folder_id = excluded.folder_id,
                            name = excluded.name,
                            extension = excluded.extension,
                            size_bytes = excluded.size_bytes,
                            modified_at = excluded.modified_at,
                            content_text = excluded.content_text,
                            indexed_at = datetime('now')
                        """,
                        (
                            folder_id,
                            filename,
                            str_path,
                            extension,
                            size_bytes,
                            modified_at,
                            content_text,
                        ),
                    )
                indexed_count += 1

        stale_paths = set(existing_map.keys()) - seen_paths
        if stale_paths:
            conn.executemany(
                "DELETE FROM files WHERE path = ?",
                [(p,) for p in stale_paths],
            )

        conn.execute(
            "UPDATE folders SET last_indexed_at = ? WHERE id = ?",
            (datetime.now().isoformat(timespec="seconds"), folder_id),
        )

    return indexed_count, skipped_count


def rebuild_all_folders(force: bool = False) -> dict:
    start = time.perf_counter()
    total_indexed = 0
    total_skipped = 0

    with get_connection() as conn:
        folders = conn.execute("SELECT id, path FROM folders").fetchall()

    for folder in folders:
        indexed, skipped = index_folder(folder["id"], folder["path"], force=force)
        total_indexed += indexed
        total_skipped += skipped

    duration_ms = int((time.perf_counter() - start) * 1000)
    return {
        "status": "ok",
        "indexed_files": total_indexed,
        "skipped_files": total_skipped,
        "duration_ms": duration_ms,
    }
