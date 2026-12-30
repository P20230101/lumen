@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

set "VENV_PY=.venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
  echo [Lumen] First-time setup: creating isolated .venv and installing core dependencies...
  python -m venv .venv
  if errorlevel 1 (
    echo [ERROR] Python 3.10+ not found on PATH. Download Portable Lumen.exe from GitHub Releases or install Python 3.10+.
    pause
    exit /b 1
  )
  "%VENV_PY%" -m pip install --upgrade pip
  "%VENV_PY%" -m pip install -r requirements.txt
  if errorlevel 1 (
    echo [ERROR] Dependency installation failed.
    pause
    exit /b 1
  )
)

"%VENV_PY%" -B run_hub.py --open-browser %*
