@echo off
title Universal Novel AI - Celery Worker

echo ============================================
echo   Universal Novel AI - Celery Worker
echo ============================================
echo.

set PYTHONUTF8=1

:: Activate venv
call venv\Scripts\activate.bat

echo [INFO] Starting Celery Worker...
echo.

:: Start celery worker
venv\Scripts\celery.exe -A celery_worker.celery_app worker --loglevel=info -P solo

echo.
pause
