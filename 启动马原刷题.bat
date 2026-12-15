@echo off
cd /d "%~dp0"
where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw quiz_app\main.py
) else (
    start "" python quiz_app\main.py
)
