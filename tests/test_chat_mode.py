"""💬 채팅 모드 — 말풍선 여러 마디 · 대화 기록 저장/복구 · 웹 검색 토글."""

import importlib
import json
import os
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from dk_tamagotchi import engine as engine_module
from dk_tamagotchi import web
from dk_tamagotchi.engine import CHAT_KEEP, TamagotchiEngine

REPO = Path(__file__).resolve().parent.parent
STATIC = REPO / "static"


@pytest.fixture()
def engine(tmp_path):
    (tmp_path / "data").mkdir()
    for name in ("sample_novel.txt", "sample_fishing.txt"):
        shutil.copy(REPO / "data" / name, tmp_path / "data" / name)
    eng = TamagotchiEngine(tmp_path)
    yield eng
    eng.close()


def fake_ollama(monkeypatch, reply="책장을 보니 ESP32 PWM은 LEDC로 냅니다."):
    from dk_tamagotchi import ollama

    calls = []

    def chat(prompt, model="", host=None, system=None, history=None, **kwargs):
        calls.append({"prompt": prompt, "history": history or [], "system": system or ""})
        return {"reply": reply, "model": model or "qwen2.5:3b", "elapsed_s": 1.0, "eval_count": 10}

    monkeypatch.setattr(ollama, "chat", chat)
    monkeypatch.setattr(engine_module.ollama_client, "status", lambda *a, **k: {"online": True, "models": [{"name": "qwen2.5:3b"}]})
    monkeypatch.setattr(
        engine_module.ollama_client,
        "chat",
        chat,
    )
    return calls


# ---------------------------------------------------------------- 여러 마디
def test_blank_chat_carries_previous_turns(engine, monkeypatch):
    seen = {}
    real_encode = engine.tokenizer.encode

    def spy(text, add_bos=False):
        seen["text"] = text
        return real_encode(text, add_bos=add_bos)

    monkeypatch.setattr(engine.tokenizer, "encode", spy)
    engine.chat("첫 질문이야", max_new_tokens=4)
    engine.chat("두 번째 질문이야", max_new_tokens=4)
    assert "나: 첫 질문이야" in seen["text"]
    assert "너:" in seen["text"], "앞선 대답도 문맥에 들어가야 합니다"
    assert seen["text"].strip().endswith("나: 두 번째 질문이야")


def test_chat_records_both_modes(engine, monkeypatch):
    engine.chat("안녕?", max_new_tokens=4)
    fake_ollama(monkeypatch)
    body = engine.chat("ESP32 PWM?", mode="smart")
    assert body["ok"] is True
    history = engine.chat_history()["items"]
    assert [entry["role"] for entry in history] == ["user", "assistant", "user", "assistant"]
    assert history[0]["mode"] == "blank" and history[3]["mode"] == "smart"
    assert history[3]["model"] == "qwen2.5:3b"
    assert body["entries"][0]["id"] == history[2]["id"]


def test_smart_chat_gets_history_from_server(engine, monkeypatch):
    fake_ollama(monkeypatch)
    engine.chat("첫 번째 질문", mode="smart")
    calls = fake_ollama(monkeypatch)
    engine.chat("두 번째 질문", mode="smart")
    sent = calls[-1]["history"]
    assert [item["role"] for item in sent][:2] == ["user", "assistant"]
    assert sent[0]["content"] == "첫 번째 질문"


def test_chat_history_is_bounded(engine):
    for i in range(CHAT_KEEP + 12):
        engine._record_chat("user", f"메시지 {i}", "blank")
    assert len(engine.chat_history()["items"]) == CHAT_KEEP


# ---------------------------------------------------------------- 저장/복구
def test_chat_history_survives_restart(engine):
    engine.chat("기억해 줄래?", max_new_tokens=4)
    engine.close()
    again = TamagotchiEngine(engine.root)
    try:
        items = again.chat_history()["items"]
        assert len(items) == 2
        assert items[0]["text"] == "기억해 줄래?"
        assert (again.root / "chats.json").exists()
    finally:
        again.close()


def test_clear_chat_history(engine):
    engine.chat("지울 대화", max_new_tokens=4)
    cleared = engine.clear_chat_history()
    assert cleared["cleared"] == 2
    assert engine.chat_history()["items"] == []
    payload = json.loads((engine.root / "chats.json").read_text(encoding="utf-8"))
    assert payload == []


# ---------------------------------------------------------------- 웹 검색 토글
def test_web_toggle_is_used_by_smart_chat(engine, monkeypatch):
    calls = []
    monkeypatch.setattr(
        web,
        "search",
        lambda query, limit=2, timeout=web.TIMEOUT: calls.append(query) or [
            {"title": "ESP32", "url": "https://ko.wikipedia.org/wiki/ESP32", "text": "ESP32 PWM 은 LEDC." * 10, "source": "ko.wikipedia.org", "lang": "ko"}
        ],
    )
    fake_ollama(monkeypatch)
    engine.chat("ESP32 PWM?", mode="smart")
    assert calls == [], "토글이 꺼져 있으면 웹을 찾지 않습니다"
    engine.set_web_search(True)
    body = engine.chat("ESP32 PWM?", mode="smart")
    assert calls, "토글이 켜져 있으면 웹을 찾습니다"
    assert body["web_sources"][0]["title"] == "ESP32"


def test_request_can_override_web_toggle(engine, monkeypatch):
    calls = []
    monkeypatch.setattr(
        web,
        "search",
        lambda query, limit=2, timeout=web.TIMEOUT: calls.append(query) or [
            {"title": "ESP32", "url": "https://x/esp32", "text": "ESP32 PWM 은 LEDC." * 10, "source": "x", "lang": "ko"}
        ],
    )
    fake_ollama(monkeypatch)
    engine.set_web_search(True)
    engine.chat("ESP32?", mode="smart", web=False)
    assert calls == [], "요청에서 web=False 면 이번만 웹을 건너뜁니다"


# ---------------------------------------------------------------- 앱 API
@pytest.fixture(scope="module")
def client(tmp_path_factory):
    home = tmp_path_factory.mktemp("dkchat")
    (home / "data").mkdir()
    for name in ("sample_novel.txt", "sample_fishing.txt"):
        shutil.copy(REPO / "data" / name, home / "data" / name)
    os.environ["DK_HOME"] = str(home)
    import app as app_module

    importlib.reload(app_module)
    with TestClient(app_module.app) as test_client:
        yield test_client, app_module, home
    app_module.engine.close()
    os.environ.pop("DK_HOME", None)


def test_chat_api_returns_entries_and_history(client):
    test_client, _, _ = client
    body = test_client.post("/api/chat", json={"prompt": "안녕?", "max_new_tokens": 6}).json()
    assert body["ok"] is True
    assert [entry["role"] for entry in body["entries"]] == ["user", "assistant"]
    history = test_client.get("/api/chat/history").json()
    assert history["count"] >= 2
    assert history["items"][-1]["role"] == "assistant"

    cleared = test_client.post("/api/chat/clear").json()
    assert cleared["cleared"] >= 2
    assert test_client.get("/api/chat/history").json()["items"] == []


def test_chat_api_rejects_empty_prompt(client):
    test_client, _, _ = client
    assert test_client.post("/api/chat", json={"prompt": "   "}).status_code == 400


def test_chat_api_web_flag_reaches_engine(client, monkeypatch):
    test_client, app_module, _ = client
    from dk_tamagotchi import ollama

    seen = {}

    def search(query, limit=2, timeout=web.TIMEOUT):
        seen["query"] = query
        return [{"title": "ESP32", "url": "https://x/esp32", "text": "ESP32 PWM 은 LEDC.", "source": "x", "lang": "ko"}]

    monkeypatch.setattr(web, "search", search)
    monkeypatch.setattr(ollama, "chat", lambda *a, **k: {"reply": "웹 참고 답변", "model": "qwen2.5:3b", "elapsed_s": 0.4})
    monkeypatch.setattr(engine_module.ollama_client, "status", lambda *a, **k: {"online": True, "models": [{"name": "qwen2.5:3b"}]})
    body = test_client.post("/api/chat", json={"prompt": "ESP32?", "mode": "smart", "web": True}).json()
    assert seen["query"] == "ESP32?"
    assert body["web_sources"]
    assert test_client.post("/api/chat/clear").status_code == 200


# ---------------------------------------------------------------- 화면 자산
def test_chat_ui_has_bubbles_and_tools():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert "💬 채팅" in html
    for node in ("chat-log", "btn-web", "btn-chat-clear", "chat-count", "chat-input"):
        assert f'id="{node}"' in html
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    for fn in ("renderChatLog", "sendChat", "pushMessage", "messageHtml", "loadChatHistory", "renderWebButton"):
        assert f"function {fn}" in js, f"{fn} 가 없어요"
    css = (STATIC / "style.css").read_text(encoding="utf-8")
    for selector in (".msg.me", ".msg.ai", ".bubble-body", ".chat-tools", ".web-learn"):
        assert selector in css
