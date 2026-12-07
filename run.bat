@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title DK-Tamagotchi-AI

echo ============================================
echo    DK-Tamagotchi-AI  v0.2
echo ============================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python not found.
    echo         Install Python 3.10 or newer: https://www.python.org/downloads/
    echo         In the installer, be sure to check "Add python.exe to PATH".
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] First run: creating the virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create the virtual environment.
        pause
        exit /b 1
    )
) else (
    echo [1/3] Virtual environment OK
)

echo [2/3] Checking required packages...
".venv\Scripts\python.exe" -c "import torch, fastapi, uvicorn, multipart" >nul 2>nul
if errorlevel 1 (
    echo         Installing. The first time can take a few minutes...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Package installation failed. Check your internet connection.
        pause
        exit /b 1
    )
) else (
    echo         Already installed.
)

echo [3/3] Starting the server. Your browser will open shortly.
echo         Press Ctrl+C in this window to stop.
echo.
".venv\Scripts\python.exe" app.py
echo.
echo Server stopped.
pause
