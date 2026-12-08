"""🧠 똑똑한 모드(올라마 + 내 책장) · v0.4 새 API 테스트."""

import importlib
import json
import os
import shutil
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from dk_tamagotchi import ollama

REPO = Path(__file__).resolve().parent.parent
STATIC = REPO / "static"


# ---------------------------------------------------------------- 가짜 올라마
def free_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


class FakeOllama(BaseHTTPRequestHandler):
    requests: list[dict] = []

    def log_message(self, *args):  # 조용히
        pass

    def _send(self, payload: dict, code: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/tags":
            self._send(
                {
                    "models": [
                        {
                            "name": "qwen2.5:3b",
                            "size": 1_900_000_000,
                            "details": {"family": "qwen2", "parameter_size": "3B", "quantization_level": "Q4_K_M"},
                        },
                        {
                            "name": "llama3.2:1b",
                            "size": 1_300_000_000,
                            "details": {"family": "llama", "parameter_size": "1B"},
                        },
                    ]
                }
            )
        else:
            self._send({"error": "not found"}, 404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        FakeOllama.requests.append({"path": self.path, "body": body})
        if self.path != "/api/chat":
            self._send({"error": "not found"}, 404)
            return
        if body.get("model") == "없는모델:1b":
            self._send({"error": "model '없는모델:1b' not found"}, 404)
            return
        self._send(
            {
                "model": body.get("model"),
                "message": {"role": "assistant", "content": "ESP32의 PWM은 LEDC로 냅니다. 18번 핀이 무난해요."},
                "done": True,
                "eval_count": 21,
                "prompt_eval_count": 88,
                "total_duration": 1_500_000_000,
            }
        )


@pytest.fixture(scope="module")
def fake_ollama():
    port = free_port()
    server = ThreadingHTTPServer(("127.0.0.1", port), FakeOllama)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()


# ---------------------------------------------------------------- 클라이언트
def make_home(tmp_path_factory, name: str) -> Path:
    home = tmp_path_factory.mktemp(name)
    (home / "data").mkdir()
    for filename in ("sample_novel.txt", "sample_fishing.txt"):
        shutil.copy(REPO / "data" / filename, home / "data" / filename)
    return home


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    home = make_home(tmp_path_factory, "dksmart")
    os.environ["DK_HOME"] = str(home)
    import app as app_module

    importlib.reload(app_module)
    with TestClient(app_module.app) as test_client:
        yield test_client, app_module, home
    app_module.engine.close()
    os.environ.pop("DK_HOME", None)


# ---------------------------------------------------------------- ollama 클라이언트
def test_status_offline_is_friendly():
    status = ollama.status(f"http://127.0.0.1:{free_port()}", timeout=0.5)
    assert status["online"] is False
    assert status["models"] == []
    assert "올라마" in status["message"]
    assert status["hint"]


def test_status_lists_models(fake_ollama):
    status = ollama.status(fake_ollama)
    assert status["online"] is True
    names = [m["name"] for m in status["models"]]
    assert names == ["llama3.2:1b", "qwen2.5:3b"]
    assert status["model"] == "llama3.2:1b"
    assert status["models"][1]["parameters"] == "3B"


def test_chat_sends_system_prompt_and_history(fake_ollama):
    FakeOllama.requests.clear()
    reply = ollama.chat(
        "PWM 핀 알려줘",
        model="qwen2.5:3b",
        host=fake_ollama,
        system="[내 책장 참고]\nESP32 PWM 은 LEDC",
        history=[{"role": "user", "content": "안녕"}, {"role": "assistant", "content": "안녕하세요"}],
    )
    assert "PWM" in reply["reply"]
    assert reply["eval_count"] == 21
    sent = FakeOllama.requests[-1]["body"]
    assert sent["stream"] is False
    roles = [m["role"] for m in sent["messages"]]
    assert roles == ["system", "user", "assistant", "user"]
    assert "내 책장 참고" in sent["messages"][0]["content"]


def test_chat_missing_model_is_friendly(fake_ollama):
    with pytest.raises(ollama.OllamaError) as exc:
        ollama.chat("질문", model="없는모델:1b", host=fake_ollama)
    assert "모델" in str(exc.value)
    assert "ollama pull" in exc.value.hint


# ---------------------------------------------------------------- 새 API
def test_state_has_v04_fields(client):
    test_client, _, _ = client
    state = test_client.get("/api/state").json()
    assert state["brain"] == "blank"
    assert state["continuous"]["on"] is False
    assert state["endless"]["reached"] is False
    assert state["books"]["count"] >= 1
    assert "arduino_esp32_basics.txt" in state["books"]["names"]
    assert state["taught"]["chars"] == 0


def test_books_endpoints(client):
    test_client, _, _ = client
    listing = test_client.get("/api/books").json()
    names = [b["name"] for b in listing["items"]]
    assert "arduino_esp32_basics.txt" in names

    res = test_client.post(
        "/api/books/upload",
        files={"file": ("내책.txt", ("아이들과 만든 ESP32 시계 이야기입니다. " * 4).encode("utf-8"), "text/plain")},
    )
    assert res.status_code == 200
    assert res.json()["book"]["name"] == "내책.txt"

    bad = test_client.post("/api/books/upload", files={"file": ("x.exe", b"MZ", "application/octet-stream")})
    assert bad.status_code == 400

    hits = test_client.get("/api/books/search", params={"q": "ESP32 시계", "k": 2}).json()
    assert hits["query"] == "ESP32 시계"
    assert any(hit["book"] == "내책.txt" for hit in hits["hits"])

    deleted = test_client.post("/api/books/delete", json={"name": "내책.txt"})
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] == "내책.txt"
    assert test_client.post("/api/books/delete", json={"name": "없음.txt"}).status_code == 400


def test_brain_switch_persists(client):
    test_client, _, home = client
    assert test_client.get("/api/brain").json()["brain"] == "blank"
    res = test_client.post("/api/brain", json={"mode": "🧠 똑똑한 모드"})
    assert res.status_code == 200
    assert res.json()["brain"] == "smart"
    assert json.loads((home / "state.json").read_text(encoding="utf-8"))["brain"] == "smart"

    assert test_client.post("/api/brain", json={"mode": "이상한모드"}).status_code == 400
    assert test_client.post("/api/brain", json={"mode": "blank"}).json()["brain"] == "blank"


def test_ollama_endpoint_offline_is_200(client, monkeypatch):
    test_client, _, _ = client
    from dk_tamagotchi import engine as engine_module

    monkeypatch.setattr(engine_module.ollama_client, "default_host", lambda: f"http://127.0.0.1:{free_port()}")
    body = test_client.get("/api/ollama").json()
    assert body["online"] is False
    assert "올라마" in body["message"]
    assert body["models"] == []


def test_ollama_endpoint_online(client, fake_ollama, monkeypatch):
    test_client, _, _ = client
    from dk_tamagotchi import engine as engine_module

    monkeypatch.setattr(engine_module.ollama_client, "default_host", lambda: fake_ollama)
    body = test_client.get("/api/ollama").json()
    assert body["online"] is True
    assert [m["name"] for m in body["models"]] == ["llama3.2:1b", "qwen2.5:3b"]
    selected = test_client.post("/api/ollama/model", json={"name": "qwen2.5:3b"})
    assert selected.status_code == 200
    assert selected.json()["model"] == "qwen2.5:3b"


def test_smart_chat_uses_bookshelf_and_ollama(client, fake_ollama, monkeypatch):
    test_client, _, _ = client
    from dk_tamagotchi import engine as engine_module

    monkeypatch.setattr(engine_module.ollama_client, "default_host", lambda: fake_ollama)
    FakeOllama.requests.clear()
    body = test_client.post(
        "/api/chat",
        json={
            "prompt": "ESP32 PWM 핀 번호 알려줘",
            "mode": "smart",
            "model": "qwen2.5:3b",
            "history": [{"role": "user", "content": "안녕"}],
        },
    ).json()
    assert body["ok"] is True
    assert "PWM" in body["reply"]
    assert body["mode"] == "smart"
    assert "arduino_esp32_basics.txt" in body["books"]
    assert body["sources"] and body["sources"][0]["preview"]

    sent = FakeOllama.requests[-1]["body"]
    system = sent["messages"][0]["content"]
    assert "《arduino_esp32_basics.txt》" in system, "책장 구절이 프롬프트에 들어가야 합니다"
    assert "LEDC" in system


def test_smart_chat_without_ollama_does_not_crash(client, monkeypatch):
    test_client, _, _ = client
    from dk_tamagotchi import engine as engine_module

    monkeypatch.setattr(engine_module.ollama_client, "default_host", lambda: f"http://127.0.0.1:{free_port()}")
    body = test_client.post("/api/chat", json={"prompt": "ESP32 PWM", "mode": "smart"}).json()
    assert body["ok"] is False
    assert "올라마" in body["error"]
    assert body["reply"] == ""
    assert "arduino_esp32_basics.txt" in body["books"], "올라마가 없어도 책장 검색은 보여 줍니다"


def test_blank_chat_still_works(client):
    test_client, _, _ = client
    body = test_client.post("/api/chat", json={"prompt": "안녕?", "max_new_tokens": 8}).json()
    assert body["mode"] == "blank"
    assert body["ok"] is True
    assert len(body["frames"]) >= 8


def test_continuous_and_teach_endpoints(client):
    test_client, _, _ = client
    started = test_client.post("/api/continuous", json={"on": True}).json()
    assert started["on"] is True
    import time

    for _ in range(200):
        if test_client.get("/api/state").json()["steps"] >= 4:
            break
        time.sleep(0.05)
    assert test_client.get("/api/continuous").json()["on"] is True

    stopped = test_client.post("/api/continuous", json={"on": False}).json()
    assert stopped["on"] is False
    assert stopped["saved"]["name"].endswith(".pt")

    taught = test_client.post("/api/teach", json={"text": "내 이름은 정훈이야.\n취미는 낚시야."}).json()
    assert taught["added_lines"] == 2
    state = test_client.get("/api/state").json()
    assert state["taught"]["lines"] == 2

    upload = test_client.post(
        "/api/teach/upload",
        files={"file": ("말.txt", "오늘은 ESP32로 시계를 만들었다.\n".encode("utf-8"), "text/plain")},
    )
    assert upload.status_code == 200
    assert upload.json()["lines"] >= 3

    assert test_client.post("/api/teach", json={"text": "  "}).status_code == 400


# ---------------------------------------------------------------- 화면 자산
def test_index_shows_v04_controls():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    for text in ("v0.4", "무한 학습", "똑똑한 모드", "백지 모드", "내 책장", "가르치기"):
        assert text in html, f"{text} 가 화면에 없어요"
    for node in ("btn-infinite", "infinite-status", "brain-smart", "brain-blank", "ollama-model",
                 "books-list", "book-file", "btn-teach", "teach-text", "endless-line"):
        assert f'id="{node}"' in html, f"#{node} 가 없어요"


def test_app_js_wires_new_api():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    for endpoint in ("/api/continuous", "/api/brain", "/api/ollama", "/api/books", "/api/teach", "/api/chat"):
        assert endpoint in js
    for fn in ("renderInfinite", "renderBrain", "renderBooks", "renderTaught", "sendChat"):
        assert f"function {fn}" in js


def test_style_has_v04_pieces():
    css = (STATIC / "style.css").read_text(encoding="utf-8")
    for selector in (".infinite", ".brain-switch", ".books-list", ".endless-line", ".ollama-bar"):
        assert selector in css
