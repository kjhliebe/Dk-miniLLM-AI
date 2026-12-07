#!/usr/bin/env bash
# 리눅스 / 맥에서 실행 (윈도우는 run.bat 을 더블클릭)
set -e
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  echo "[1/3] 가상환경을 만듭니다..."
  python3 -m venv .venv
fi

echo "[2/3] 패키지를 확인합니다..."
if ! .venv/bin/python -c "import torch, fastapi, uvicorn, multipart" >/dev/null 2>&1; then
  .venv/bin/python -m pip install --upgrade pip
  .venv/bin/python -m pip install -r requirements.txt
fi

echo "[3/3] 서버를 시작합니다 (http://127.0.0.1:5000)"
exec .venv/bin/python app.py "$@"
