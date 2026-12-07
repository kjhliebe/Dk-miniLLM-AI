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
    echo [오류] Python 이 없습니다.
    echo        https://www.python.org/downloads/ 에서 3.10 이상을 설치하고
    echo        설치 화면에서 "Add python.exe to PATH" 를 꼭 체크하세요.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] 처음 실행이라 가상환경을 만듭니다...
    python -m venv .venv
    if errorlevel 1 (
        echo [오류] 가상환경 생성에 실패했습니다.
        pause
        exit /b 1
    )
) else (
    echo [1/3] 가상환경 확인 완료
)

echo [2/3] 필요한 패키지를 확인합니다...
".venv\Scripts\python.exe" -c "import torch, fastapi, uvicorn, multipart" >nul 2>nul
if errorlevel 1 (
    echo        설치 중입니다. 처음 한 번은 몇 분 걸립니다...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [오류] 패키지 설치에 실패했습니다. 인터넷 연결을 확인하세요.
        pause
        exit /b 1
    )
) else (
    echo        이미 설치되어 있습니다.
)

echo [3/3] 서버를 시작합니다. 잠시 뒤 브라우저가 열립니다.
echo        끄려면 이 창에서 Ctrl+C 를 누르세요.
echo.
".venv\Scripts\python.exe" app.py
echo.
echo 서버가 멈췄습니다.
pause
