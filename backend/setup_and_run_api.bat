@echo off
title Universal Novel AI - API Server

set PYTHONUTF8=1

echo.
echo ============================================
echo   Universal Novel AI - API Server
echo ============================================
echo.

:: Check virtual environment
if not exist "venv\Scripts\activate.bat" (
    echo [INFO] Virtual environment not found, creating...
    python -m venv venv
)

:: Activate venv
call venv\Scripts\activate.bat

:: Upgrade pip
echo [INFO] Upgrading pip...
python -m pip install --upgrade pip

:: Install dependencies
if exist requirements.txt (
    echo [INFO] Installing dependencies...
    pip install -r requirements.txt
) else (
    echo [WARNING] requirements.txt not found, skipping.
)

echo.
echo [INFO] Starting API server on 127.0.0.1:8000...
echo.

:: Start server
uvicorn api.main:app --host 127.0.0.1 --port 8000 --reload

echo.
pause
