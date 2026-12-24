import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import uvicorn
import webview

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
DIST_DIR = ROOT_DIR / "frontend" / "dist"
DATES_SCRIPT = ROOT_DIR / "scripts" / "generate_demo_files.py"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app


def _restore_demo_dates() -> None:
    if DATES_SCRIPT.exists():
        subprocess.run(
            [sys.executable, str(DATES_SCRIPT), "--dates-only"],
            check=False,
        )


def _find_free_port(preferred: int = 8000) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", preferred)) != 0:
            return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_for_server(port: int, timeout: float = 10.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.1)


def main() -> None:
    if not DIST_DIR.exists():
        raise FileNotFoundError(
            "Папка frontend/dist не найдена. Сначала выполните: cd frontend && npm run build"
        )

    _restore_demo_dates()

    port = _find_free_port(8000)
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()
    _wait_for_server(port)

    webview.create_window(
        title="Smart File Finder",
        url=f"http://127.0.0.1:{port}",
        width=760,
        height=620,
        min_size=(620, 480),
        background_color="#09090b",
    )
    webview.start()

    server.should_exit = True
    server_thread.join(timeout=2)
    os._exit(0)


if __name__ == "__main__":
    main()
