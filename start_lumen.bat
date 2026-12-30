@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -B run_hub.py --open-browser %*
