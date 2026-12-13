@echo off
TITLE Philly Restaurant RAG Agent - Backend Setup
echo ====================================================
echo Setting up the backend (Python virtual environment)
echo ====================================================

cd /d "%~dp0backend"

:: Python 3.11+ is required (developed on 3.13)
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python was not found. Install Python 3.11 or newer from python.org and try again.
    pause
    exit /b 1
)

if not exist venv (
    echo [INFO] Creating Python virtual environment...
    python -m venv venv
)

echo [INFO] Activating virtual environment...
call venv\Scripts\activate.bat

echo [INFO] Upgrading pip...
python -m pip install --upgrade pip

:: Install the exact versions pinned in requirements.txt (never overwrite it here)
echo [INFO] Installing backend dependencies from requirements.txt...
pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Installing dependencies failed. See the messages above.
    pause
    exit /b 1
)

:: The API keys live in backend\.env, which is never committed
if not exist .env (
    copy .env.example .env >nul
    echo.
    echo [ACTION NEEDED] Created backend\.env from .env.example.
    echo                 Open it and add your OPENAI_API_KEY and PINECONE_API_KEY.
)

echo.
echo ====================================================
echo Backend setup complete. Start it with start_backend.bat
echo ====================================================
pause
