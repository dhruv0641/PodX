@echo off
title PodX - Elite Knowledge AI Podcast Studio
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo PodX environment missing. Run python -m venv .venv then .venv\Scripts\python.exe -m pip install -r requirements.txt
  pause
  exit /b 1
)
".venv\Scripts\python.exe" scripts\launch_studio.py

pause
