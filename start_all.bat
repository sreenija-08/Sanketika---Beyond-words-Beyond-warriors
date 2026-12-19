@echo off
title Sanketika Launcher
echo ========================================================
echo Launching Sanketika (Frontend + Backend)
echo ========================================================
start "Sanketika Backend (Port 8000)" cmd /k "%~dp0start_backend.bat"
timeout /t 2 >nul
start "Sanketika Frontend (Port 3000)" cmd /k "%~dp0start_frontend.bat"
echo.
echo Both servers are launching in separate windows!
echo - Backend:  http://localhost:8000 (Docs: http://localhost:8000/docs)
echo - Frontend: http://localhost:3000
echo.
pause
