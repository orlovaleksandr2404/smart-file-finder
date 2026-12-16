import platform
import subprocess
from pathlib import Path


def _is_wsl() -> bool:
    return "microsoft" in platform.release().lower()


def _pick_folder_wsl() -> str | None:
    ps_script = (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$f = New-Object System.Windows.Forms.FolderBrowserDialog; "
        "$f.Description = 'Выберите папку для индексации'; "
        "if ($f.ShowDialog() -eq 'OK') { Write-Output $f.SelectedPath }"
    )
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", ps_script],
        capture_output=True,
        text=True,
        timeout=120,
    )
    win_path = result.stdout.strip()
    if not win_path:
        return None

    wsl_res = subprocess.run(
        ["wslpath", "-u", win_path],
        capture_output=True,
        text=True,
        check=True,
    )
    return wsl_res.stdout.strip()


def _pick_folder_tk() -> str | None:
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        selected = filedialog.askdirectory(title="Выберите папку для индексации")
    finally:
        root.destroy()
    return selected or None


def open_native_folder_dialog() -> str | None:
    if _is_wsl():
        return _pick_folder_wsl()
    return _pick_folder_tk()


def validate_folder_path(raw_path: str) -> str:
    path = Path(raw_path).expanduser().resolve()
    if not path.exists() or not path.is_dir():
        raise ValueError(f"Папка не существует: {raw_path}")
    return str(path)
