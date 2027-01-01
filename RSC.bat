@echo off
setlocal
set "PROJECT_DIR=%~dp0"
if exist "%PROJECT_DIR%.venv\Scripts\pythonw.exe" (
    start "" "%PROJECT_DIR%.venv\Scripts\pythonw.exe" -m sens_calc %*
) else (
    pythonw -m sens_calc %*
)
