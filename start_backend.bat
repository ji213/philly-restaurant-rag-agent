@echo off
TITLE Philly Restaurant RAG Agent - Backend
echo Starting FastAPI backend...

cd /d "%~dp0backend"

if not exist "venv" (
    echo [INFO] No virtual environment yet: running first-time setup...
    python -m venv venv
)

call venv\Scripts\activate.bat

:: Quick when everything is already installed; picks up new packages after a git pull
echo [INFO] Installing / verifying dependencies...
pip install -q -r requirements.txt

if not exist .env (
    echo [ERROR] backend\.env is missing. Copy backend\.env.example to backend\.env and add your API keys.
    pause
    exit /b 1
)

echo [INFO] Starting Uvicorn on http://localhost:8000 ...
uvicorn main:app --reload
pause
