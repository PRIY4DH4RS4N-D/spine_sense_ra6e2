@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe web\server.py --replay --open
pause
