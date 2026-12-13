@echo off
TITLE Philly Restaurant RAG Agent - Frontend
echo ====================================================
echo Starting Philly Restaurant Agent Frontend (Vite)
echo ====================================================

cd /d "%~dp0frontend"

:: Quick when nothing changed; picks up new packages after a git pull
echo [INFO] Installing / verifying frontend dependencies...
call npm install --no-audit --no-fund

echo [INFO] Launching Vite development server on http://localhost:5173 ...
call npm run dev

pause
