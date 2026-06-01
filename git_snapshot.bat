@echo off
echo ============================================
echo   Git Snapshot Script - Pre-Backup
echo ============================================

cd /d "%~dp0"

:: Check git init
if not exist ".git" (
    echo [INFO] Git not initialized, running git init...
    git init
    if errorlevel 1 (
        echo [ERROR] git init failed. Please check if Git is installed.
        pause
        exit /b 1
    )
    echo [OK] Git repository initialized.
) else (
    echo [OK] Git repository exists.
)

:: Stage all files
echo [INFO] Staging all changes (git add .)...
git add .
if errorlevel 1 (
    echo [ERROR] git add failed.
    pause
    exit /b 1
)
echo [OK] Files staged.

:: Get date/time
for /f "tokens=1-3 delims=/: " %%a in ('echo %date%') do (
    set YYYY=%%c
    set MM=%%a
    set DD=%%b
)
for /f "tokens=1-2 delims=: " %%a in ('echo %time%') do (
    set HH=%%a
    set MIN=%%b
)

if "%MM:~1%"=="" set MM=0%MM%
if "%DD:~1%"=="" set DD=0%DD%
if "%HH:~1%"=="" set HH=0%HH%

set COMMIT_MSG=Pre-Backup [%YYYY%-%MM%-%DD% %HH%:%MIN%]

echo [INFO] Committing: %COMMIT_MSG%
git commit -m "%COMMIT_MSG%"
if errorlevel 1 (
    echo [WARN] Commit failed (nothing to commit), continuing.
) else (
    echo [OK] Committed successfully.
)

echo ============================================
echo   Git snapshot complete.
echo ============================================
