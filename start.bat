@echo off
title NetPulse Launcher
echo ==========================================
echo       Starting NetPulse Dashboard
echo ==========================================

for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8000 ^| findstr LISTENING') do (
    echo Stopping stale process on port 8000 - PID %%a
    taskkill /F /PID %%a >nul 2>&1
)

echo Launching FastAPI Backend on Port 8000...
start "NetPulse Backend" cmd /k "cd /d "%~dp0backend" && call venv\Scripts\activate && uvicorn main:app --reload --port 8000"

echo Launching React Frontend on Port 5173...
start "NetPulse Frontend" cmd /k "cd /d "%~dp0frontend" && npm run dev"

timeout /t 3 /nobreak >nul
start http://localhost:5173

echo NetPulse is live at http://localhost:5173
