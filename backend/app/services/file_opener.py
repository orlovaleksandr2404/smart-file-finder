import base64
import os
import platform
import subprocess
from pathlib import Path
from typing import Literal

from app.db import get_connection


def _is_wsl() -> bool:
    return "microsoft" in platform.release().lower()


def _is_inside_tracked_folders(target: Path) -> bool:
    with get_connection() as conn:
        rows = conn.execute("SELECT path FROM folders").fetchall()

    for row in rows:
        folder_path = Path(row["path"]).expanduser().resolve()
        if target == folder_path or target.is_relative_to(folder_path):
            return True
    return False


def _to_windows_path(linux_path: Path) -> str:
    res = subprocess.run(
        ["wslpath", "-w", str(linux_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return res.stdout.strip()


def _run_powershell(script: str) -> None:
    # UTF-16LE base64,
    encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    subprocess.Popen(
        [
            "powershell.exe",
            "-NoProfile",
            "-WindowStyle",
            "Hidden",
            "-EncodedCommand",
            encoded,
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def open_path_in_os(raw_path: str, mode: Literal["file", "folder"] = "file") -> str:
    target = Path(raw_path).expanduser().resolve()

    if not target.exists():
        raise FileNotFoundError(f"Файл или папка не найдены: {raw_path}")

    if not _is_inside_tracked_folders(target):
        raise PermissionError(
            "Доступ запрещён: путь не находится в проиндексированных папках"
        )

    if mode == "file" and target.is_dir():
        mode = "folder"

    system = platform.system()

    if _is_wsl():
        win_path = _to_windows_path(target)
        safe_path = win_path.replace("'", "''")
        if mode == "folder":
            if target.is_file():
                ps_script = f"Start-Process explorer.exe -ArgumentList '/select,\"{safe_path}\"'"
            else:
                ps_script = f"Start-Process explorer.exe -ArgumentList '\"{safe_path}\"'"
        else:
            ps_script = f"Start-Process -FilePath '{safe_path}'"
        _run_powershell(ps_script)
        return (
            "Папка открыта в Проводнике Windows"
            if mode == "folder"
            else "Файл открыт в Windows"
        )

    if system == "Windows":
        if mode == "folder":
            if target.is_file():
                subprocess.Popen(f'explorer /select,"{target}"')
            else:
                os.startfile(str(target))
            return "Папка открыта в Проводнике"
        os.startfile(str(target))
        return "Файл открыт программой по умолчанию"

    if system == "Darwin":
        if mode == "folder" and target.is_file():
            subprocess.Popen(["open", "-R", str(target)])
        else:
            subprocess.Popen(["open", str(target)])
        return "Папка открыта в Finder" if mode == "folder" else "Файл открыт"

    # Linux
    open_target = target.parent if (mode == "folder" and target.is_file()) else target
    subprocess.Popen(["xdg-open", str(open_target)])
    return "Папка открыта в файловом менеджере" if mode == "folder" else "Файл открыт"
