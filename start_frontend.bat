@echo off
title Sanketika Frontend (React + Vite)
cd /d "%~dp0frontend"
echo ===================================================
echo Starting Sanketika Frontend (React + Vite + Recharts)
echo ===================================================
if not exist "node_modules\" (
    echo Installing npm dependencies...
    call npm install
)
echo Launching Vite Dev Server on http://localhost:3000 ...
call npm run dev
pause
