@echo off
REM Echo demo launcher. Opens 3 terminals: Ollama (best-effort), FastAPI, Next.js.
setlocal
set ROOT=%~dp0

echo [Echo] Starting Ollama (best-effort, ignore if already running)...
start "Ollama" cmd /k "ollama serve"

timeout /t 2 /nobreak >nul

echo [Echo] Starting FastAPI backend on :8000...
start "Echo backend" cmd /k "cd /d %ROOT% && uvicorn backend.server:app --host 0.0.0.0 --port 8000 --reload"

timeout /t 2 /nobreak >nul

echo [Echo] Starting Next.js frontend on :3000...
start "Echo frontend" cmd /k "cd /d %ROOT%frontend && npm run dev"

timeout /t 3 /nobreak >nul

echo.
echo Open:
echo   Landing:  http://localhost:3000
echo   App:      http://localhost:3000/app
echo   Backend:  http://localhost:8000/api/health
echo.
echo Press any key to exit launcher (leaves the 3 terminals running).
pause >nul
