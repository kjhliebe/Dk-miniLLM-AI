"""DK-Tamagotchi-AI 웹 서버 (FastAPI).

    python app.py            # http://127.0.0.1:5000 (브라우저 자동 열기)
    python app.py --no-open  # 브라우저를 열지 않음
"""

from __future__ import annotations

import argparse
import os
import threading
import time
import webbrowser
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from dk_tamagotchi.engine import TamagotchiEngine
from dk_tamagotchi.tokenizer import JamoTokenizer

ROOT = Path(os.environ.get("DK_HOME") or Path(__file__).resolve().parent).resolve()
STATIC_DIR = ROOT / "static"
if not STATIC_DIR.exists():  # 코드 폴더와 데이터 폴더를 분리했을 때 대비
    STATIC_DIR = Path(__file__).resolve().parent / "static"
PORT = int(os.environ.get("DK_PORT", "5000"))
HOST = os.environ.get("DK_HOST", "127.0.0.1")

app = FastAPI(title="DK-Tamagotchi-AI", version="0.2.0")
engine = TamagotchiEngine(ROOT)
tokenizer = engine.tokenizer


# ---------------------------------------------------------------- 모델
class FeedBody(BaseModel):
    steps: int = Field(default=100, ge=1, le=20000)


class AutoBody(BaseModel):
    on: bool


class ChatBody(BaseModel):
    prompt: str = ""
    max_new_tokens: int = Field(default=32, ge=4, le=120)
    temperature: float = Field(default=0.9, ge=0.0, le=1.5)


class CheckpointBody(BaseModel):
    label: str = ""


class CheckpointName(BaseModel):
    name: str


class DatasetBody(BaseModel):
    name: str


class SettingsBody(BaseModel):
    num_threads: int = Field(ge=1, le=64)


class CharacterBody(BaseModel):
    species: str = Field(min_length=1, max_length=24)


# ---------------------------------------------------------------- API
@app.get("/api/state")
def get_state():
    return engine.state()


@app.get("/api/health")
def health():
    return {"ok": True, "time": time.strftime("%Y-%m-%d %H:%M:%S")}


@app.post("/api/feed")
def feed(body: FeedBody):
    return engine.feed(body.steps)


@app.post("/api/auto")
def auto(body: AutoBody):
    return engine.set_auto(body.on)


@app.post("/api/chat")
def chat(body: ChatBody):
    try:
        return engine.chat(body.prompt, body.max_new_tokens, body.temperature)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/datasets")
def datasets():
    return {"items": engine.datasets(), "current": engine.dataset_name}


@app.post("/api/datasets/select")
def select_dataset(body: DatasetBody):
    try:
        return engine.load_dataset(body.name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/datasets/upload")
async def upload_dataset(file: UploadFile = File(...)):
    content = await file.read()
    try:
        return engine.upload_dataset(file.filename or "upload.txt", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/checkpoints")
def checkpoints():
    return {"items": engine.list_checkpoints()}


@app.post("/api/checkpoints/save")
def save_checkpoint(body: CheckpointBody | None = None):
    return engine.save_checkpoint(label=(body.label if body else ""))


@app.post("/api/checkpoints/load")
def load_checkpoint(body: CheckpointName):
    try:
        return engine.load_checkpoint(body.name)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/checkpoints/delete")
def delete_checkpoint(body: CheckpointName):
    return engine.delete_checkpoint(body.name)


@app.post("/api/reset")
def reset():
    return engine.reset()


@app.post("/api/settings")
def settings(body: SettingsBody):
    return engine.set_num_threads(body.num_threads)


@app.get("/api/interview")
def interview():
    return engine.interview_state()


@app.get("/api/characters")
def characters():
    return {"items": engine.characters(), "current": engine.character}


@app.post("/api/character")
def select_character(body: CharacterBody):
    try:
        return engine.set_character(body.species)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/tokenize")
def tokenize(text: str = ""):
    ids = engine.tokenizer.encode(text[:200])
    return {
        "ids": ids,
        "labels": [engine.tokenizer.token(i).label for i in ids],
        "frames": engine.tokenizer.frames(ids),
        "text": engine.tokenizer.decode(ids),
        "vocab_size": engine.tokenizer.vocab_size,
        "vocab": engine.tokenizer.describe(),
    }


@app.get("/api/vocab")
def vocab():
    return {
        "vocab_size": tokenizer.vocab_size,
        "describe": tokenizer.describe(),
        "tokens": tokenizer.symbol_table(),
    }


# ---------------------------------------------------------------- 화면
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/gallery")
def gallery():
    """다섯 친구 × 여섯 단계 도감."""
    return FileResponse(STATIC_DIR / "gallery.html")


@app.exception_handler(404)
def not_found(request, exc):  # noqa: ARG001
    return JSONResponse({"detail": "없는 주소예요."}, status_code=404)


def _open_browser_later(url: str, delay: float = 1.2) -> None:
    def run() -> None:
        time.sleep(delay)
        try:
            webbrowser.open(url)
        except Exception:
            pass

    threading.Thread(target=run, daemon=True).start()


def main() -> None:
    parser = argparse.ArgumentParser(description="DK-Tamagotchi-AI")
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--no-open", action="store_true", help="브라우저를 열지 않습니다")
    args = parser.parse_args()
    url = f"http://{args.host}:{args.port}"
    if not args.no_open:
        _open_browser_later(url)
    print("=" * 52)
    print(" 🥚 DK-Tamagotchi-AI  v0.2")
    print(f" 주소: {url}")
    print(f" 파라미터: {engine.model.num_params():,}개 · 어휘: {tokenizer.vocab_size}개")
    print(f" CPU 스레드: {engine.num_threads}  (끄려면 Ctrl+C)")
    print("=" * 52)
    import uvicorn

    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
