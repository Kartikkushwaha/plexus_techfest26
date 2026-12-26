@echo off
rem Double-click this file to run the website on your own computer.
cd /d "%~dp0backend"
if not exist .env (
  copy .env.example .env >nul
  echo Fill in backend\.env first, save it, then run this file again.
  notepad .env
  exit /b
)
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
pip install -q -r requirements.txt
start "" http://localhost:8000
uvicorn main:app --port 8000
pause
