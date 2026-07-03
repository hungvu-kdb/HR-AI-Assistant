@echo off
REM ============================================================
REM  HR AI Assistant - POC launcher
REM  Starts backend (FastAPI) + frontend (Vite) and opens the app.
REM ============================================================
setlocal
cd /d "%~dp0"

echo ============================================
echo   HR AI Assistant - starting up...
echo ============================================

REM --- Backend first-time setup ---------------------------------
if not exist "backend\venv" (
    echo [backend] Creating virtual environment...
    python -m venv backend\venv
    echo [backend] Installing dependencies ^(first run, may take a few minutes^)...
    backend\venv\Scripts\python.exe -m pip install --disable-pip-version-check -r backend\requirements.txt
)

if not exist "backend\.env" (
    echo [backend] Creating .env from .env.example...
    copy "backend\.env.example" "backend\.env" >nul
)

REM --- Frontend first-time setup --------------------------------
if not exist "frontend\node_modules" (
    echo [frontend] Installing npm packages ^(first run, may take a few minutes^)...
    pushd frontend
    call npm install
    popd
)

REM --- Launch backend in its own window -------------------------
echo [backend] Launching API server on http://localhost:8000 ...
start "HR Assistant - Backend" /D "%~dp0backend" cmd /k venv\Scripts\python.exe -m uvicorn app.main:app --port 8000

REM --- Launch frontend in its own window ------------------------
echo [frontend] Launching dev server on http://localhost:5173 ...
start "HR Assistant - Frontend" /D "%~dp0frontend" cmd /k npm run dev

REM --- Wait for the frontend to come up, then open browser ------
echo Waiting for servers to start...
timeout /t 8 /nobreak >nul
start "" "http://localhost:5173"

echo.
echo ============================================
echo   HR Assistant is starting in two windows.
echo   App:      http://localhost:5173
echo   API docs: http://localhost:8000/docs
echo   Close those windows to stop the servers.
echo ============================================
endlocal
