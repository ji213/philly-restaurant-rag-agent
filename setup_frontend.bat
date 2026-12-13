@echo off
TITLE Philly Restaurant RAG Agent - Frontend Setup
echo ====================================================
echo Setting up the frontend (React + Vite + TypeScript)
echo ====================================================

cd /d "%~dp0frontend"

:: Node.js 20.19+ or 22.12+ is required by Vite 8 (developed on Node 22)
node --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js was not found. Install the LTS version from nodejs.org and try again.
    pause
    exit /b 1
)
for /f "delims=" %%v in ('node --version') do echo [INFO] Using Node %%v

:: npm ci installs the exact versions in package-lock.json, from a clean node_modules.
:: Every package (React, Tailwind, Radix, TypeScript, Vitest, ...) is listed in package.json.
echo [INFO] Installing frontend dependencies...
call npm ci
if errorlevel 1 (
    echo [ERROR] Installing dependencies failed. See the messages above.
    pause
    exit /b 1
)

:: Optional: only needed if the backend is not at http://localhost:8000
if not exist .env.local (
    copy .env.example .env.local >nul
    echo [INFO] Created frontend\.env.local from .env.example ^(backend URL^).
)

echo.
echo [INFO] Running the unit tests to confirm the install...
call npm test

echo.
echo ====================================================
echo Frontend setup complete. Start it with start_frontend.bat
echo ====================================================
pause
