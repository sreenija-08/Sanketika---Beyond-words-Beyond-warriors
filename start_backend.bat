@echo off
title Sanketika Backend (FastAPI + Uvicorn)
cd /d "%~dp0backend"
echo ===================================================
echo Starting Sanketika Backend (FastAPI + Uvicorn)
echo ===================================================
if exist ".venv312\Scripts\activate.bat" (
    call .venv312\Scripts\activate.bat
) else if exist "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
)
echo Launching FastAPI Server on http://localhost:8000 ...
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
pause
