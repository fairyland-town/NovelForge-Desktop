@echo off
title Universal Novel AI - Launcher

:: Start backend
start "Backend" cmd /c "uvicorn api.main:app --app-dir backend --reload"

:: Start frontend
start "Frontend" cmd /c "cd /d %~dp0frontend && npm run dev"

:: Wait then open browser
ping 127.0.0.1 -n 4 > nul
start http://localhost:5173

exit
