"""DK-Tamagotchi-AI 웹 서버 (FastAPI).

    python app.py             # 창 모드(엣지/크롬 앱 창)로 실행
    python app.py --no-open   # 창을 열지 않음
    python app.py --browser   # 기본 브라우저 탭으로 열기

윈도우에서 run.bat 을 더블클릭하면 지금 콘솔 창에서 이 파일이 바로 돌고,
가벼운 앱 창(1200×860)이 함께 열린다. 그 창을 닫으면 서버도 같이 꺼진다.
콘솔 창은 서버 로그와 오류를 그대로 보여 주고, 서버가 끝나도 저절로 닫히지 않는다.
이미 서버가 켜져 있으면 새로 띄우지 않고 기존 서버의 창만 다시 연다.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from dk_tamagotchi.bookshelf import BookError
from dk_tamagotchi.engine import TamagotchiEngine
from dk_tamagotchi.tokenizer import JamoTokenizer

ROOT = Path(os.environ.get("DK_HOME") or Path(__file__).resolve().parent).resolve()
STATIC_DIR = ROOT / "static"
if not STATIC_DIR.exists():  # 코드 폴더와 데이터 폴더를 분리했을 때 대비
    STATIC_DIR = Path(__file__).resolve().parent / "static"
PORT = int(os.environ.get("DK_PORT", "5000"))
HOST = os.environ.get("DK_HOST", "127.0.0.1")
WINDOW_SIZE = (1200, 860)
VERSION = "0.4.0"

app = FastAPI(title="DK-Tamagotchi-AI", version=VERSION)
engine = TamagotchiEngine(ROOT)
tokenizer = engine.tokenizer

# 창 모드에서 화면이 살아 있음을 알리는 표시. 창을 닫으면 서버도 내린다.
WINDOW_SEEN = threading.Event()


# ---------------------------------------------------------------- 모델
class FeedBody(BaseModel):
    steps: int = Field(default=100, ge=1, le=20000)


class AutoBody(BaseModel):
    on: bool


class ChatBody(BaseModel):
    prompt: str = ""
    max_new_tokens: int = Field(default=32, ge=4, le=120)
    temperature: float = Field(default=0.9, ge=0.0, le=1.5)
    mode: str | None = None
    model: str | None = None
    history: list[dict] | None = None
    web: bool | None = None


class WebLearnBody(BaseModel):
    target: str = Field(default="", max_length=600)
    to_dataset: bool = True
    to_books: bool = True
    limit: int = Field(default=1, ge=1, le=5)


class WebSearchBody(BaseModel):
    on: bool


class ContinuousBody(BaseModel):
    on: bool


class BrainBody(BaseModel):
    mode: str = Field(min_length=1, max_length=24)


class TeachBody(BaseModel):
    text: str = Field(default="", max_length=200_000)


class BookName(BaseModel):
    name: str


class OllamaModelBody(BaseModel):
    name: str = Field(default="", max_length=120)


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
    return {"ok": True, "app": "dk-tamagotchi", "version": VERSION, "time": time.strftime("%Y-%m-%d %H:%M:%S")}


@app.post("/api/ping")
def ping():
    """앱 창이 살아 있다는 신호. 창을 닫으면 이 신호가 끊긴다."""
    WINDOW_SEEN.set()
    return {"ok": True}


@app.post("/api/feed")
def feed(body: FeedBody):
    return engine.feed(body.steps)


@app.post("/api/auto")
def auto(body: AutoBody):
    return engine.set_auto(body.on)


@app.post("/api/chat")
def chat(body: ChatBody):
    try:
        return engine.chat(
            body.prompt,
            body.max_new_tokens,
            body.temperature,
            mode=body.mode,
            model=body.model,
            history=body.history,
            web=body.web,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/chat/history")
def chat_history(limit: int = 200):
    """💬 지금까지의 대화 (앱을 다시 켜도 남는다)."""
    return engine.chat_history(limit=max(1, min(limit, 500)))


@app.post("/api/chat/clear")
def chat_clear():
    return engine.clear_chat_history()


@app.get("/api/web/search")
def web_search_state():
    return engine.web_search_status()


@app.post("/api/web/search")
def web_search_set(body: WebSearchBody):
    return engine.set_web_search(body.on)


@app.get("/api/web/preview")
def web_preview(q: str = "", limit: int = 1):
    """불러오기 전에 무엇을 가져올지 미리 보기 (저장 안 함)."""
    try:
        return engine.web_preview(q, limit=max(1, min(limit, 5)))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/web/learn")
def web_learn(body: WebLearnBody):
    """🌐 인터넷 자료를 가져와 학습 데이터와 내 책장에 넣는다."""
    try:
        return engine.web_learn(body.target, to_dataset=body.to_dataset, to_books=body.to_books, limit=body.limit)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/continuous")
def continuous(body: ContinuousBody):
    """♾️ 무한 연속 학습 켜기/끄기."""
    return engine.set_continuous(body.on)


@app.get("/api/continuous")
def continuous_status():
    return engine.continuous_status()


@app.post("/api/teach")
def teach(body: TeachBody):
    """내가 쓴 문장을 가르친다 (data/taught.txt 에 쌓이고 학습 데이터에 붙는다)."""
    try:
        return engine.teach(body.text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/teach/upload")
async def teach_upload(file: UploadFile = File(...)):
    content = await file.read()
    try:
        return engine.teach_file(file.filename or "taught.txt", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/teach/clear")
def teach_clear():
    try:
        return engine.clear_taught()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/brain")
def brain_state():
    return {"brain": engine.brain, "model": engine.ollama_model}


@app.post("/api/brain")
def set_brain(body: BrainBody):
    try:
        return engine.set_brain(body.mode)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/ollama")
def ollama_status():
    """올라마가 켜져 있는지 + 설치된 모델 목록 (꺼져 있어도 200 + 안내)."""
    return engine.ollama_status()


@app.post("/api/ollama/model")
def ollama_model(body: OllamaModelBody):
    try:
        return engine.set_ollama_model(body.name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/books")
def books():
    return {"items": engine.bookshelf.list_books(), "dir": "books/", **engine.bookshelf.summary()}


@app.post("/api/books/upload")
async def book_upload(file: UploadFile = File(...)):
    content = await file.read()
    try:
        info = engine.bookshelf.add_book(file.filename or "book.txt", content)
    except BookError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"book": info, **engine.bookshelf.summary()}


@app.post("/api/books/delete")
def book_delete(body: BookName):
    try:
        return engine.bookshelf.delete_book(body.name)
    except BookError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/books/search")
def book_search(q: str = "", k: int = 3):
    """내 책장에서 질문과 가까운 구절 찾기 (디버깅·미리보기용)."""
    k = max(1, min(int(k), 8))
    hits = engine.bookshelf.search(q, top_k=k)
    return {"query": q, "hits": hits, "books": sorted({h["book"] for h in hits})}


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
    """세 캐릭터 × 여섯 단계 도감."""
    return FileResponse(STATIC_DIR / "gallery.html")


@app.exception_handler(404)
def not_found(request, exc):  # noqa: ARG001
    return JSONResponse({"detail": "없는 주소예요."}, status_code=404)


# ---------------------------------------------------------------- 창 모드 도우미
def log(message: str) -> None:
    """pythonw(콘솔 없음)에서도 남도록 파일에도 적는다."""
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] {message}"
    print(line, flush=True)
    try:
        with (ROOT / "dk-tamagotchi.log").open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        pass


def alert(message: str) -> None:
    """콘솔이 없을 때도 사용자가 알 수 있게 윈도우 메시지 창을 띄운다."""
    log(message)
    if os.name == "nt":
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, message, "DK-Tamagotchi-AI", 0x10)
        except Exception:
            pass


def find_browser() -> tuple[str, str] | None:
    """엣지/크롬 실행 파일을 찾는다. (이름, 경로) 또는 None."""
    if os.name == "nt":
        local = os.environ.get("LOCALAPPDATA", "")
        for name, exe, hints in (
            (
                "Edge",
                "msedge.exe",
                [
                    Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application",
                    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Microsoft/Edge/Application",
                    Path(local) / "Microsoft/Edge/Application" if local else None,
                ],
            ),
            (
                "Chrome",
                "chrome.exe",
                [
                    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google/Chrome/Application",
                    Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Google/Chrome/Application",
                    Path(local) / "Google/Chrome/Application" if local else None,
                ],
            ),
        ):
            for base in hints:
                if base is None:
                    continue
                candidate = base / exe
                if candidate.exists():
                    return name, str(candidate)
        return None
    for name, exe in (
        ("Chrome", "google-chrome"),
        ("Chromium", "chromium"),
        ("Chromium", "chromium-browser"),
        ("Edge", "microsoft-edge"),
    ):
        found = shutil.which(exe)
        if found:
            return name, found
    return None


def open_app_window(url: str) -> subprocess.Popen | None:
    """가벼운 앱 창(--app)으로 연다. 전용 프로필을 써서 창을 닫으면 프로세스가 끝난다."""
    found = find_browser()
    if not found:
        return None
    _, exe = found
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache")
    profile = base / "DkTamagotchi" / "app-window"
    try:
        profile.mkdir(parents=True, exist_ok=True)
        args = [
            exe,
            f"--app={url}",
            f"--window-size={WINDOW_SIZE[0]},{WINDOW_SIZE[1]}",
            f"--user-data-dir={profile}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-features=Translate",
        ]
        log(f"앱 창을 엽니다: {exe}")
        return subprocess.Popen(
            args,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
        )
    except OSError as exc:
        log(f"앱 창을 열지 못했습니다: {exc}")
        return None


def open_ui(url: str, mode: str = "auto") -> subprocess.Popen | None:
    """mode: auto(앱 창 → 실패하면 기본 브라우저), browser, none."""
    if mode == "none":
        return None
    if mode in ("auto", "window"):
        proc = open_app_window(url)
        if proc is not None:
            return proc
    try:
        webbrowser.open(url)
    except Exception as exc:  # 브라우저를 못 열어도 서버는 살아 있게
        log(f"브라우저를 열지 못했습니다: {exc}")
    return None


def ui_after_ready(url: str, mode: str) -> None:
    """서버가 응답할 때까지 기다렸다가 창을 연다 (연결 거부 화면 방지)."""
    for _ in range(80):
        if probe_server(url, timeout=0.4) is not None:
            break
        time.sleep(0.25)
    proc = open_ui(url, mode)
    if proc is not None:
        watch_window(proc)


def watch_window(proc: subprocess.Popen) -> None:
    """앱 창이 닫히면 서버를 내린다. 창이 한 번도 화면에 오지 않았다면 건드리지 않는다."""
    try:
        proc.wait()
    except Exception:
        return
    if not WINDOW_SEEN.is_set():  # 창이 안 떴거나 바로 실패한 경우 — 서버는 유지
        log("앱 창 프로세스가 일찍 끝났지만 화면 신호가 없어 서버를 유지합니다.")
        return
    log("앱 창을 닫아 서버를 종료합니다.")
    time.sleep(0.4)
    try:
        engine.close()
    finally:
        os._exit(0)


def probe_server(url: str, timeout: float = 1.5) -> dict | None:
    """같은 포트에 DK 서버가 이미 떠 있는지 확인한다."""
    try:
        with urllib.request.urlopen(url + "/api/health", timeout=timeout) as res:
            data = json.loads(res.read().decode("utf-8"))
        if isinstance(data, dict) and data.get("ok"):
            return data
    except Exception:
        return None
    return None


def ensure_streams() -> None:
    """pythonw(콘솔 없음)에서는 stdout/stderr 가 None 이라 로그 파일로 돌린다."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    try:
        stream = (ROOT / "dk-tamagotchi.log").open("a", encoding="utf-8", buffering=1)
    except OSError:
        return
    if sys.stdout is None:
        sys.stdout = stream
    if sys.stderr is None:
        sys.stderr = stream


def main() -> None:
    ensure_streams()
    parser = argparse.ArgumentParser(description="DK-Tamagotchi-AI")
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--no-open", action="store_true", help="창을 열지 않습니다")
    parser.add_argument("--browser", action="store_true", help="기본 브라우저 탭으로 엽니다")
    parser.add_argument("--window", action="store_true", help="앱 창으로 엽니다(기본)")
    parser.add_argument("--fresh", action="store_true", help="이미 켜져 있어도 새로 띄웁니다")
    args = parser.parse_args()

    mode = "none" if args.no_open else ("browser" if args.browser else "window")
    url = f"http://{args.host}:{args.port}"

    # 이미 켜져 있으면 새 서버를 만들지 않고 창만 다시 연다 (포트 충돌 없음)
    if not args.fresh:
        running = probe_server(url)
        if running is not None:
            log(f"이미 실행 중인 서버를 찾았습니다: {url}")
            open_ui(url, mode)
            return

    if mode != "none":
        threading.Thread(target=ui_after_ready, args=(url, mode), daemon=True).start()

    log("=" * 52)
    log(f" 🗡️  DK-Tamagotchi-AI  v{VERSION}")
    log(f" 주소: {url}")
    log(f" 파라미터: {engine.model.num_params():,}개 · 어휘: {tokenizer.vocab_size}개")
    log(f" CPU 스레드: {engine.num_threads}  (끄려면 창을 닫거나 Ctrl+C)")
    log("=" * 52)

    import uvicorn

    try:
        uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    except OSError as exc:
        alert(
            f"포트 {args.port} 을(를) 열 수 없습니다.\n"
            f"{exc}\n\n"
            "이미 다른 프로그램이 쓰고 있다면 DK_PORT 를 바꿔 실행해 주세요."
        )
        raise SystemExit(1)
    except KeyboardInterrupt:
        pass
    finally:
        log("서버를 종료합니다.")
        try:
            engine.close()  # 무한 학습 중이었다면 마지막 체크포인트를 남긴다
        except Exception as exc:  # 종료 중 오류로 창이 남지 않게
            log(f"종료 정리 실패: {exc}")


if __name__ == "__main__":
    main()
