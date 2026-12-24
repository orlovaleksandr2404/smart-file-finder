@echo off
setlocal

set "ROOT_DIR=%~dp0"
set "BACKEND_DIR=%ROOT_DIR%backend"
set "FRONTEND_DIR=%ROOT_DIR%frontend"

python --version >nul 2>&1
if errorlevel 1 (
    echo [Error] Python not found in PATH. Install Python 3.11+ with "Add python.exe to PATH".
    pause
    exit /b 1
)

call npm -v >nul 2>&1
if errorlevel 1 (
    echo [Error] npm not found in PATH. Install Node.js LTS.
    pause
    exit /b 1
)

if not exist "%ROOT_DIR%.env" (
    copy "%ROOT_DIR%.env.example" "%ROOT_DIR%.env" >nul
    echo [Info] Created .env from .env.example. Add LLM_API_KEY for AI search.
)

if exist "%ROOT_DIR%scripts\generate_demo_files.py" (
    python "%ROOT_DIR%scripts\generate_demo_files.py" --dates-only
)

if not exist "%BACKEND_DIR%\.venv" (
    echo [1/3] Creating Python venv and installing backend dependencies...
    python -m venv "%BACKEND_DIR%\.venv"
    if errorlevel 1 goto :fail
    "%BACKEND_DIR%\.venv\Scripts\pip.exe" install -r "%BACKEND_DIR%\requirements.txt"
    if errorlevel 1 goto :fail
)

if not exist "%FRONTEND_DIR%\node_modules" (
    echo [2/3] Installing frontend dependencies...
    pushd "%FRONTEND_DIR%"
    call npm install
    if errorlevel 1 (
        popd
        goto :fail
    )
    popd
)

if /I "%~1"=="--desktop" goto :desktop

echo [3/3] Starting FastAPI backend and Vite frontend...
start "Smart File Finder API" /D "%BACKEND_DIR%" cmd /k ".venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000"

timeout /t 2 /nobreak >nul
echo Frontend: http://localhost:5173
echo Swagger:  http://127.0.0.1:8000/docs

pushd "%FRONTEND_DIR%"
call npm run dev
popd
pause
exit /b 0

:desktop
if not exist "%FRONTEND_DIR%\dist\index.html" (
    echo [3/3] Building frontend...
    pushd "%FRONTEND_DIR%"
    call npm run build
    if errorlevel 1 (
        popd
        goto :fail
    )
    popd
)

"%BACKEND_DIR%\.venv\Scripts\python.exe" -c "import webview" >nul 2>&1
if errorlevel 1 (
    echo Installing pywebview...
    "%BACKEND_DIR%\.venv\Scripts\pip.exe" install pywebview
    if errorlevel 1 goto :fail
)

echo Starting Smart File Finder desktop window...
"%BACKEND_DIR%\.venv\Scripts\python.exe" "%ROOT_DIR%desktop.py"
if errorlevel 1 goto :fail
exit /b 0

:fail
echo.
echo [Error] Failed to start Smart File Finder. See details above.
pause
exit /b 1
