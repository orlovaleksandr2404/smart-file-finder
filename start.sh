#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
MODE="${1:-web}"

if ! command -v npm >/dev/null 2>&1 && [ -s "$HOME/.nvm/nvm.sh" ]; then
  source "$HOME/.nvm/nvm.sh"
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "[Ошибка] python3 не найден."
  exit 1
fi

if ! command -v npm >/dev/null 2>&1; then
  echo "[Ошибка] npm не найден. Установите Node.js LTS."
  exit 1
fi

if [ ! -f "$ROOT_DIR/.env" ]; then
  cp "$ROOT_DIR/.env.example" "$ROOT_DIR/.env"
  echo "[Инфо] Создан файл .env из .env.example."
  echo "       Укажите LLM_API_KEY в .env (иначе поиск будет работать в резервном режиме без AI)."
fi

if [ -f "$ROOT_DIR/scripts/generate_demo_files.py" ]; then
  python3 "$ROOT_DIR/scripts/generate_demo_files.py" --dates-only
fi

if [ ! -d "$BACKEND_DIR/.venv" ]; then
  echo "[1/3] Создание виртуального окружения Python и установка зависимостей..."
  python3 -m venv "$BACKEND_DIR/.venv"
  "$BACKEND_DIR/.venv/bin/pip" install --upgrade pip
  "$BACKEND_DIR/.venv/bin/pip" install -r "$BACKEND_DIR/requirements.txt"
fi

if [ ! -d "$FRONTEND_DIR/node_modules" ]; then
  echo "[2/3] Установка зависимостей фронтенда (npm install)..."
  (cd "$FRONTEND_DIR" && npm install)
fi

if [ "$MODE" = "--desktop" ]; then
  if [ ! -f "$FRONTEND_DIR/dist/index.html" ]; then
    echo "[3/3] Сборка фронтенда (npm run build)..."
    (cd "$FRONTEND_DIR" && npm run build)
  fi

  if ! "$BACKEND_DIR/.venv/bin/python" -c "import webview" >/dev/null 2>&1; then
    echo "Установка pywebview..."
    "$BACKEND_DIR/.venv/bin/pip" install pywebview
  fi

  echo "Запуск десктопного окна Smart File Finder..."
  exec "$BACKEND_DIR/.venv/bin/python" "$ROOT_DIR/desktop.py"
fi

BACK_PID=""
cleanup() {
  if [ -n "$BACK_PID" ] && kill -0 "$BACK_PID" 2>/dev/null; then
    echo ""
    echo "Останавливаю бэкенд (PID $BACK_PID)..."
    kill "$BACK_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT INT TERM

echo "[3/3] Запуск FastAPI (http://127.0.0.1:8000) и Vite (http://localhost:5173)..."
(
  cd "$BACKEND_DIR"
  exec "$BACKEND_DIR/.venv/bin/uvicorn" app.main:app --host 127.0.0.1 --port 8000
) &
BACK_PID=$!

for _ in $(seq 1 20); do
  if curl -sf http://127.0.0.1:8000/api/health >/dev/null 2>&1; then
    break
  fi
  sleep 0.5
done

echo ""
echo " Smart File Finder запущен!"
echo " Интерфейс: http://localhost:5173"
echo " Swagger:   http://127.0.0.1:8000/docs"
echo " Для остановки нажмите Ctrl+C"
echo ""

cd "$FRONTEND_DIR"
npm run dev
