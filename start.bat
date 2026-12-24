@echo off
chcp 65001 >nul
setlocal

set "ROOT_DIR=%~dp0"
set "BACKEND_DIR=%ROOT_DIR%backend"
set "FRONTEND_DIR=%ROOT_DIR%frontend"

if not exist "%ROOT_DIR%.env" (
    copy "%ROOT_DIR%.env.example" "%ROOT_DIR%.env" >nul
    echo [Инфо] Создан .env из .env.example. Впишите LLM_API_KEY для AI-поиска.
)

if exist "%ROOT_DIR%scripts\generate_demo_files.py" (
    python "%ROOT_DIR%scripts\generate_demo_files.py" --dates-only
)

if not exist "%BACKEND_DIR%\.venv" (
    echo [1/3] Создание venv и установка Python-зависимостей...
    python -m venv "%BACKEND_DIR%\.venv"
    "%BACKEND_DIR%\.venv\Scripts\pip.exe" install -r "%BACKEND_DIR%\requirements.txt"
)

if not exist "%FRONTEND_DIR%\node_modules" (
    echo [2/3] Установка зависимостей фронтенда...
    pushd "%FRONTEND_DIR%"
    call npm install
    popd
)

if /I "%~1"=="--desktop" goto :desktop

echo [3/3] Запуск бэкенда и фронтенда...
start "Smart File Finder API" /D "%BACKEND_DIR%" cmd /k ".venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000"

timeout /t 2 /nobreak >nul
echo Интерфейс: http://localhost:5173
echo Swagger:   http://127.0.0.1:8000/docs

pushd "%FRONTEND_DIR%"
call npm run dev
popd
exit /b 0

:desktop
if not exist "%FRONTEND_DIR%\dist\index.html" (
    echo [3/3] Сборка фронтенда...
    pushd "%FRONTEND_DIR%"
    call npm run build
    popd
)

"%BACKEND_DIR%\.venv\Scripts\python.exe" -c "import webview" >nul 2>&1
if errorlevel 1 (
    echo Установка pywebview...
    "%BACKEND_DIR%\.venv\Scripts\pip.exe" install pywebview
)

echo Запуск десктопного окна Smart File Finder...
"%BACKEND_DIR%\.venv\Scripts\python.exe" "%ROOT_DIR%desktop.py"
exit /b %errorlevel%
