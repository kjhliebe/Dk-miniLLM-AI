@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title DK-Tamagotchi-AI

rem ============================================================
rem  DK-Tamagotchi-AI  v0.4  -  console launcher
rem  The server runs in THIS window, so every message stays
rem  visible. The window waits at the end instead of closing.
rem ============================================================

where python >nul 2>nul
if errorlevel 1 goto NOPYTHON

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] First run: creating the virtual environment...
    python -m venv .venv
    if errorlevel 1 goto VENVFAIL
) else (
    echo [1/3] Virtual environment OK
)

echo [2/3] Checking required packages...
".venv\Scripts\python.exe" -c "import torch, fastapi, uvicorn, multipart" >nul 2>nul
if errorlevel 1 (
    echo         Installing. The first time can take a few minutes...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto PIPFAIL
) else (
    echo         Already installed.
)

rem Optional: pypdf is only used to read PDF books. Missing it never blocks startup.
".venv\Scripts\python.exe" -c "import pypdf" >nul 2>nul
if errorlevel 1 (
    echo         Optional: installing pypdf for PDF books. Skip this if offline.
    ".venv\Scripts\python.exe" -m pip install pypdf >nul 2>nul
)

echo [3/3] Starting the server in this window...
echo.
echo   - The app window opens shortly. Keep this console open while you use it.
echo   - Close the app window or press Ctrl+C to stop the server.
echo   - Log file: dk-tamagotchi.log
echo.
".venv\Scripts\python.exe" app.py
if errorlevel 1 goto APPERROR

echo.
echo Server stopped.
echo   - If you closed the app window, this is normal. Press any key to close.
echo   - If the app never opened, read the messages above and dk-tamagotchi.log.
echo.
pause
exit /b 0

:APPERROR
echo.
echo [ERROR] The app stopped with an error.
echo         Read the messages above and dk-tamagotchi.log.
echo.
pause
exit /b 1

:NOPYTHON
echo [ERROR] Python not found.
echo         Install Python 3.10 or newer: https://www.python.org/downloads/
echo         In the installer, be sure to check "Add python.exe to PATH".
pause
exit /b 1

:VENVFAIL
echo [ERROR] Failed to create the virtual environment.
echo         Check free disk space and Python installation, then run run.bat again.
pause
exit /b 1

:PIPFAIL
echo [ERROR] Package installation failed. Check your internet connection.
echo         If your network needs a proxy, set it and run run.bat again.
pause
exit /b 1
