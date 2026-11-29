@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if errorlevel 1 (
    echo Python was not found. Install Python 3.10 or later from python.org,
    echo and select "Add python.exe to PATH" during installation.
    pause
    exit /b 1
)

if exist ".venv\Scripts\python.exe" (
    set "PYTHON=.venv\Scripts\python.exe"
) else (
    py -3 -c "import numpy, pygame, PIL" >nul 2>nul
    if errorlevel 1 goto setup_environment
    set "PYTHON=py -3"
)
goto run_game

:setup_environment
echo Setting up the game's Python environment. This may take a few minutes the first time.
if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv ".venv"
    if errorlevel 1 goto setup_failed
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto setup_failed
set "PYTHON=.venv\Scripts\python.exe"

:run_game
%PYTHON% "worms_garden_3d.py" %*
if errorlevel 1 (
    echo.
    echo The game closed with an error. Read the message above, then share it when asking for help.
    pause
    exit /b 1
)
exit /b 0

:setup_failed
echo.
echo Python setup failed. Check your internet connection and install Python 3.10 or later.
pause
exit /b 1
