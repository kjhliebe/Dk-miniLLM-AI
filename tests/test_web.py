"""🌐 인터넷 자료 수집 — 위키백과 검색 · 페이지 발췌 · 학습/책장 저장 · 웹 참고 대화."""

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

from dk_tamagotchi import engine as engine_module
from dk_tamagotchi import web
from dk_tamagotchi.engine import TamagotchiEngine

REPO = Path(__file__).resolve().parent.parent
STATIC = REPO / "static"


# ---------------------------------------------------------------- 도우미
@pytest.fixture(autouse=True)
def allow_local_web(monkeypatch):
    """테스트는 127.0.0.1 의 가짜 서버를 읽어야 하므로 로컬 허용을 켠다."""
    monkeypatch.setenv("DK_WEB_ALLOW_LOCAL", "1")


def free_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


WIKI_JSON = {
    "query": {
        "pages": [
            {
                "pageid": 1,
                "ns": 0,
                "title": "ESP32",
                "index": 1,
                "fullurl": "https://ko.wikipedia.org/wiki/ESP32",
                "extract": (
                    "ESP32는 와이파이와 블루투스 기능을 모두 통합한 저비용 저전력 마이크로컨트롤러다. "
                    "듀얼코어 240MHz 로 동작하고 3.3V 로직을 쓴다. PWM은 LEDC 하드웨어로 낸다. " * 3
                ),
            },
            {
                "pageid": 2,
                "ns": 0,
                "title": "아두이노",
                "index": 2,
                "fullurl": "https://ko.wikipedia.org/wiki/아두이노",
                "extract": "아두이노는 오픈소스 하드웨어와 소프트웨어로 이루어진 전자 플랫폼이다. " * 4,
            },
        ]
    }
}


class FakeWiki(BaseHTTPRequestHandler):
    calls: list[str] = []

    def log_message(self, *args):
        pass

    def do_GET(self):
        FakeWiki.calls.append(self.path)
        body = json.dumps(WIKI_JSON, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture()
def fake_wiki():
    port = free_port()
    server = ThreadingHTTPServer(("127.0.0.1", port), FakeWiki)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()


# ---------------------------------------------------------------- 페이지 서버
PAGE_HTML = """<!doctype html><html><head><title>나는 ESP32 노트</title>
<style>body{color:red}</style><script>var x = 1;</script></head>
<body>
<nav>메뉴 링크</nav>
<header>사이트 머리말</header>
<article>
<h1>ESP32 PWM 정리</h1>
<p>ESP32의 PWM은 LEDC 하드웨어로 냅니다. ledcAttach(18, 5000, 10) 처럼 핀과 주파수를 정합니다.</p>
<p>GPIO34부터 39까지는 입력 전용이라 PWM 출력으로 쓸 수 없습니다.</p>
<ul><li>ledcWrite(pin, duty) 로 밝기를 바꿉니다.</li><li>해상도는 8~16비트입니다.</li></ul>
</article>
<footer>바닥글입니다</footer>
<div class="cookie-banner">쿠키 배너 텍스트</div>
</body></html>"""


class PageServer(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path.startswith("/missing"):
            self.send_response(404)
            self.end_headers()
            return
        if self.path.startswith("/image"):
            body = b"\x89PNG\r\n\x1a\n"
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        body = PAGE_HTML.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture()
def page_server():
    port = free_port()
    server = ThreadingHTTPServer(("127.0.0.1", port), PageServer)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()


def wiki_stub(monkeypatch, docs=None):
    """위키백과 호출을 가짜 문서로 바꾼다 (테스트에서 인터넷을 타지 않게)."""
    docs = docs if docs is not None else [
        {
            "title": "ESP32",
            "url": "https://ko.wikipedia.org/wiki/ESP32",
            "text": "ESP32는 와이파이와 블루투스를 통합한 마이크로컨트롤러다. PWM은 LEDC 로 낸다. " * 6,
            "source": "ko.wikipedia.org",
            "lang": "ko",
        }
    ]
    monkeypatch.setattr(web, "search", lambda query, limit=2, timeout=web.TIMEOUT: list(docs)[:limit])
    return docs


# ---------------------------------------------------------------- 기본 동작
def test_is_url_and_private_hosts_blocked(allow_local_web, monkeypatch):
    monkeypatch.delenv("DK_WEB_ALLOW_LOCAL", raising=False)
    assert web.is_url("https://ko.wikipedia.org/wiki/ESP32")
    assert not web.is_url("ESP32")
    for bad in ("http://localhost/x", "http://127.0.0.1:5000", "http://192.168.0.10/x", "http://169.254.1.1/x"):
        with pytest.raises(web.WebError):
            web._check_host(bad)
    monkeypatch.setenv("DK_WEB_ALLOW_LOCAL", "1")
    web._check_host("http://127.0.0.1:5000/api")  # 테스트용 예외는 통과


def test_html_to_text_keeps_body_and_drops_noise():
    title, text = web.html_to_text(PAGE_HTML)
    assert title == "나는 ESP32 노트"
    assert "LEDC 하드웨어" in text
    assert "쿠키 배너" not in text
    assert "메뉴 링크" not in text
    assert "var x = 1" not in text
    assert "바닥글" not in text


def test_fetch_reads_real_page(page_server):
    doc = web.fetch(page_server + "/esp32")
    assert doc["title"] == "나는 ESP32 노트"
    assert doc["source"] == "127.0.0.1"
    assert "ledcAttach(18, 5000, 10)" in doc["text"]
    assert "입력 전용" in doc["text"]


def test_fetch_reports_404_and_wrong_type(page_server):
    with pytest.raises(web.WebError) as exc:
        web.fetch(page_server + "/missing")
    assert "404" in str(exc.value)
    with pytest.raises(web.WebError) as exc:
        web.fetch(page_server + "/image.png")
    assert "글 페이지가 아니" in str(exc.value)


def test_fetch_rejects_non_http():
    with pytest.raises(web.WebError):
        web.fetch("ftp://example.com/a.txt")


def test_search_parses_wikipedia_json(fake_wiki, monkeypatch):
    def fake_get(url, timeout=web.TIMEOUT):
        # 실제 위키 API 주소에서 가짜 서버로 보낸다
        body = json.dumps(WIKI_JSON, ensure_ascii=False).encode("utf-8")
        return body, "utf-8", "application/json"

    monkeypatch.setattr(web, "_http_get", fake_get)
    docs = web.search("ESP32", limit=2)
    assert [d["title"] for d in docs] == ["ESP32", "아두이노"]
    assert docs[0]["source"] == "ko.wikipedia.org"
    assert "LEDC" in docs[0]["text"]
    assert docs[0]["url"].endswith("ESP32")


def test_search_falls_back_to_english(monkeypatch):
    calls = []

    def fake_get(url, timeout=web.TIMEOUT):
        calls.append(url)
        if "ko.wikipedia" in url:
            return b'{"query": {"pages": []}}', "utf-8", "application/json"
        body = json.dumps(
            {
                "query": {
                    "pages": [
                        {
                            "title": "ESP32",
                            "index": 1,
                            "fullurl": "https://en.wikipedia.org/wiki/ESP32",
                            "extract": "ESP32 is a series of low-cost microcontrollers with Wi-Fi. " * 5,
                        }
                    ]
                }
            }
        ).encode("utf-8")
        return body, "utf-8", "application/json"

    monkeypatch.setattr(web, "_http_get", fake_get)
    docs = web.search("ESP32")
    assert docs[0]["lang"] == "en"
    assert any("en.wikipedia" in url for url in calls)


def test_search_without_results_gives_hint(monkeypatch):
    monkeypatch.setattr(web, "_http_get", lambda url, timeout=web.TIMEOUT: (b'{"query":{"pages":[]}}', "utf-8", "application/json"))
    with pytest.raises(web.WebError) as exc:
        web.search("없는키워드12345")
    assert "찾지 못했" in str(exc.value)
    assert exc.value.hint


def test_collect_routes_url_and_keyword(page_server, monkeypatch):
    doc = web.collect(page_server + "/esp32")
    assert doc[0]["title"] == "나는 ESP32 노트"
    wiki_stub(monkeypatch)
    docs = web.collect("ESP32", limit=1)
    assert docs[0]["title"] == "ESP32"


def test_document_text_and_context_block():
    docs = [
        {"title": "ESP32", "url": "https://x/esp32", "text": "본문입니다. " * 200, "source": "x"}
    ]
    text = web.document_text(docs)
    assert "# ESP32" in text and "출처: https://x/esp32" in text and "수집:" in text
    block = web.context_block(docs, limit_each=100)
    assert block.startswith("[W1] ESP32 (x)")
    assert len(block) < 400
    assert web.slugify("ESP32 PWM 정리!") == "ESP32_PWM_정리"


# ---------------------------------------------------------------- 엔진
@pytest.fixture()
def engine(tmp_path):
    (tmp_path / "data").mkdir()
    for name in ("sample_novel.txt", "sample_fishing.txt"):
        shutil.copy(REPO / "data" / name, tmp_path / "data" / name)
    eng = TamagotchiEngine(tmp_path)
    yield eng
    eng.close()


def test_web_learn_saves_to_books_and_training(engine, monkeypatch):
    wiki_stub(monkeypatch)
    before = engine.state()["dataset_chars"]
    result = engine.web_learn("ESP32")
    assert result["documents"][0]["title"] == "ESP32"
    assert result["books"] and result["books"][0]["name"].startswith("web_ESP32_")
    assert result["taught"]["lines"] >= 1
    books = [b["name"] for b in engine.bookshelf.list_books()]
    assert any(name.startswith("web_ESP32_") for name in books)
    state = engine.state()
    assert state["dataset_chars"] > before
    assert state["taught"]["chars"] > 0


def test_web_learn_can_pick_only_one_target(engine, monkeypatch):
    wiki_stub(monkeypatch)
    only_books = engine.web_learn("ESP32", to_dataset=False, to_books=True)
    assert only_books["books"] and only_books["taught"] is None
    only_taught = engine.web_learn("ESP32", to_dataset=True, to_books=False)
    assert only_taught["books"] == [] and only_taught["taught"] is not None
    with pytest.raises(ValueError):
        engine.web_learn("ESP32", to_dataset=False, to_books=False)


def test_web_learn_reports_fetch_error(engine, monkeypatch):
    def boom(query, limit=2, timeout=web.TIMEOUT):
        raise web.WebError("인터넷에 연결하지 못했어요.", "확인해 주세요")

    monkeypatch.setattr(web, "search", boom)
    with pytest.raises(ValueError) as exc:
        engine.web_learn("ESP32")
    assert "인터넷" in str(exc.value)


def test_web_preview_does_not_save(engine, monkeypatch):
    wiki_stub(monkeypatch)
    books_before = len(engine.bookshelf.list_books())
    taught_before = engine.state()["taught"]["chars"]
    preview = engine.web_preview("ESP32")
    assert preview["documents"][0]["title"] == "ESP32"
    assert preview["documents"][0]["chars"] > 50
    assert len(engine.bookshelf.list_books()) == books_before
    assert engine.state()["taught"]["chars"] == taught_before


def test_web_search_toggle_persists(engine):
    assert engine.web_search_status()["web_search"] is False
    assert engine.set_web_search(True)["web_search"] is True
    assert engine.state()["web_search"] is True
    engine.close()
    again = TamagotchiEngine(engine.root)
    try:
        assert again.state()["web_search"] is True
    finally:
        again.close()


# ---------------------------------------------------------------- 앱 API
@pytest.fixture(scope="module")
def client(tmp_path_factory):
    home = tmp_path_factory.mktemp("dkweb")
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


def test_api_web_learn_and_preview(client, monkeypatch):
    test_client, _, _ = client
    wiki_stub(monkeypatch)
    preview = test_client.get("/api/web/preview", params={"q": "ESP32", "limit": 1}).json()
    assert preview["documents"][0]["title"] == "ESP32"

    learned = test_client.post("/api/web/learn", json={"target": "ESP32", "to_dataset": True, "to_books": True}).json()
    assert learned["documents"] and learned["books"] and learned["taught"]

    bad = test_client.post("/api/web/learn", json={"target": "", "to_dataset": True, "to_books": True})
    assert bad.status_code == 400


def test_api_web_search_toggle(client):
    test_client, _, home = client
    assert test_client.get("/api/web/search").json()["web_search"] is False
    assert test_client.post("/api/web/search", json={"on": True}).json()["web_search"] is True
    state = json.loads((home / "state.json").read_text(encoding="utf-8"))
    assert state["web_search"] is True
    assert test_client.post("/api/web/search", json={"on": False}).json()["web_search"] is False


def test_smart_chat_with_web_search(client, monkeypatch):
    test_client, _, _ = client
    from dk_tamagotchi import ollama

    wiki_stub(monkeypatch)
    captured = {}

    def fake_chat(prompt, model="", host=None, system=None, history=None, **kwargs):
        captured["system"] = system or ""
        return {"reply": "웹에서 찾아보니 ESP32의 PWM은 LEDC로 냅니다.", "model": model or "qwen2.5:3b", "elapsed_s": 1.2}

    monkeypatch.setattr(ollama, "chat", fake_chat)
    monkeypatch.setattr(engine_module.ollama_client, "status", lambda *a, **k: {"online": True, "models": [{"name": "qwen2.5:3b"}]})

    body = test_client.post(
        "/api/chat",
        json={"prompt": "ESP32 PWM 핀 알려줘", "mode": "smart", "web": True},
    ).json()
    assert body["ok"] is True
    assert body["web_sources"] and body["web_sources"][0]["title"] == "ESP32"
    assert body["web_sources"][0]["source"] == "ko.wikipedia.org"
    assert "[웹 참고" in captured["system"]
    assert "ESP32는 와이파이" in captured["system"]
    assert body["entries"][1]["web"] == ["ESP32"]


def test_smart_chat_survives_web_failure(client, monkeypatch):
    test_client, _, _ = client
    from dk_tamagotchi import ollama

    def boom(query, limit=2, timeout=web.TIMEOUT):
        raise web.WebError("인터넷에 연결하지 못했어요.", "네트워크 확인")

    monkeypatch.setattr(web, "search", boom)
    monkeypatch.setattr(ollama, "chat", lambda *a, **k: {"reply": "책장 기준으로 답합니다.", "model": "qwen2.5:3b", "elapsed_s": 0.5})
    monkeypatch.setattr(engine_module.ollama_client, "status", lambda *a, **k: {"online": True, "models": [{"name": "qwen2.5:3b"}]})

    body = test_client.post("/api/chat", json={"prompt": "ESP32 PWM", "mode": "smart", "web": True}).json()
    assert body["ok"] is True
    assert body["web_sources"] == []
    assert "인터넷" in body["web_error"]


def test_index_has_web_controls():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    for node in ("btn-web", "btn-chat-clear", "chat-count", "web-target", "btn-web-learn", "btn-web-preview", "web-to-dataset", "web-to-books"):
        assert f'id="{node}"' in html, f"#{node} 가 없어요"
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    for endpoint in ("/api/web/learn", "/api/web/preview", "/api/web/search", "/api/chat/history", "/api/chat/clear"):
        assert endpoint in js
