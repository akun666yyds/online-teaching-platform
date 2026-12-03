@echo off
chcp 65001 >nul
cd /d "%~dp0backend"

set "PY=%CD%\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=C:\Users\akun6\.workbuddy\binaries\python\versions\3.11.9\python.exe"
if not exist "%PY%" set "PY=python"

echo [星河课堂] 使用解释器: %PY%
"%PY%" -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
pause
