@echo off
cd /d "%~dp0"
where pythonw >nul 2>nul && (start "" pythonw kiiscan_app.py) || (python kiiscan_app.py)
