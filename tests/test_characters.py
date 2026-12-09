"""캐릭터 3종 · 무대 배경 · 창 모드 테스트."""

import importlib
import json
import os
import re
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from dk_tamagotchi import characters
from dk_tamagotchi.engine import TamagotchiEngine

REPO = Path(__file__).resolve().parent.parent
STATIC = REPO / "static"
TEXT_SUFFIXES = {".py", ".js", ".html", ".css", ".md", ".bat", ".sh", ".txt", ".json", ".svg"}
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".venv", "checkpoints", "state.json"}


@pytest.fixture(scope="module")
def home(tmp_path_factory):
    path = tmp_path_factory.mktemp("dkchar")
    (path / "data").mkdir()
    for name in ("sample_novel.txt", "sample_fishing.txt"):
        shutil.copy(REPO / "data" / name, path / "data" / name)
    return path


@pytest.fixture(scope="module")
def client(home):
    os.environ["DK_HOME"] = str(home)
    import app as app_module

    importlib.reload(app_module)
    with TestClient(app_module.app) as test_client:
        yield test_client
    app_module.engine.close()
    os.environ.pop("DK_HOME", None)


# ---------------------------------------------------------------- 목록
def test_species_catalog():
    items = characters.species_list()
    assert len(items) == 3
    keys = [s["key"] for s in items]
    assert keys == ["gwangma", "red_dragon", "cat"]
    assert len(keys) == len(set(keys))
    assert characters.DEFAULT_SPECIES in keys
    for item in items:
        for field in ("key", "name", "kind", "emoji", "tagline", "theme", "lore", "colors"):
            assert item[field], f"{item['key']} 에 {field} 가 없어요"
        assert item["colors"]["fur"].startswith("#")
        assert item["theme"] in characters.THEMES


def test_themes_match_characters():
    assert characters.theme_for("gwangma")["label"] == "중원 달밤"
    assert characters.theme_for("red_dragon")["label"] == "용암 레어"
    assert characters.theme_for("cat")["label"] == "평화로운 정원"
    assert characters.theme_for(None)["key"] == "wuxia"
    labels = {t["label"] for t in characters.theme_list()}
    assert labels == {"중원 달밤", "용암 레어", "평화로운 정원"}


def test_normalize_and_find():
    assert characters.normalize_species("cat") == "cat"
    assert characters.normalize_species("bear") == characters.DEFAULT_SPECIES
    assert characters.normalize_species(None) == characters.DEFAULT_SPECIES
    assert characters.find_species("dog") is None
    assert characters.find_species("red_dragon")["name"] == "레드 드래곤"


def test_engine_rejects_unknown_species(home):
    engine = TamagotchiEngine(home)
    try:
        with pytest.raises(ValueError):
            engine.set_character("dog")
    finally:
        engine.close()


# ---------------------------------------------------------------- API
def test_characters_endpoint(client):
    body = client.get("/api/characters").json()
    keys = [s["key"] for s in body["items"]]
    assert keys == ["gwangma", "red_dragon", "cat"]
    assert body["current"] in keys
    state = client.get("/api/state").json()
    assert state["character"] == body["current"]
    assert state["character_theme"]["key"] in {"wuxia", "lair", "garden"}


def test_select_character_persists(client, home):
    res = client.post("/api/character", json={"species": "red_dragon"})
    assert res.status_code == 200
    assert res.json()["species"] == "red_dragon"
    assert res.json()["theme"] == "lair"
    state = client.get("/api/state").json()
    assert state["character"] == "red_dragon"
    assert state["character_theme"]["label"] == "용암 레어"
    saved = json.loads((home / "state.json").read_text(encoding="utf-8"))
    assert saved["character"] == "red_dragon"


def test_character_survives_reset(client):
    client.post("/api/character", json={"species": "cat"})
    assert client.post("/api/reset").json()["ok"] is True
    state = client.get("/api/state").json()
    assert state["steps"] == 0
    assert state["character"] == "cat"


def test_select_unknown_character_is_400(client):
    res = client.post("/api/character", json={"species": "dog"})
    assert res.status_code == 400
    assert "dog" in res.json()["detail"]


def test_ping_marks_window_seen(client):
    assert client.post("/api/ping").json()["ok"] is True


# ---------------------------------------------------------------- 화면 자산
def test_character_art_covers_every_species_and_stage():
    js = (STATIC / "characters.js").read_text(encoding="utf-8")
    for key in characters.SPECIES_KEYS:
        assert f"{key}: {{" in js, f"{key} 그림이 없어요"
    for stage in ("egg", "babble", "first_word", "two_words", "sentence", "talk_back"):
        assert f'"{stage}"' in js
    for theme in ("wuxia", "lair", "garden"):
        assert f"{theme}: {{" in js
    # 기분 이모션
    for fx in ("ember", "spark", "qi", "drop", "sleep"):
        assert f'"{fx}"' in js


def test_index_has_three_stage_scenes():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert 'data-scene="wuxia"' in html
    assert html.count('class="scene scene-') == 3
    assert "scene-wuxia" in html and "scene-lair" in html and "scene-garden" in html
    assert "stage-scene" in html and "friend-pills" in html
    assert "/static/characters.js" in html
    assert "v0.4" in html


def test_dark_theme_and_scene_switch_css():
    css = (STATIC / "style.css").read_text(encoding="utf-8")
    assert '[data-scene="wuxia"]' in css
    assert '[data-scene="lair"]' in css
    assert '[data-scene="garden"]' in css
    assert "--gold" in css and "--ink" in css
    # 예전 파스텔 팔레트가 남아 있지 않은지
    assert "#fffaf0" not in css.lower()


def test_app_js_switches_scene():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "DKCharacters" in js
    assert "charSVG(" in js
    assert "applyScene(" in js
    assert "dataset.scene" in js
    assert "/api/character" in js
    assert "/api/ping" in js
    assert "localStorage" in js


def test_gallery_page(client):
    res = client.get("/gallery")
    assert res.status_code == 200
    assert "캐릭터 도감" in res.text
    assert "/static/characters.js" in res.text
    assert "세 캐릭터" in res.text


def test_no_old_theme_wording_left():
    """설명·화면 어디에도 예전 테마 이름이 남아 있지 않아야 합니다."""
    banned = ("동숲", "동물의 숲", "Animal Crossing")
    hits = []
    for path in REPO.rglob("*"):
        if path.name == "test_characters.py":
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for word in banned:
            if word in text:
                hits.append(f"{path.relative_to(REPO)}: {word}")
    assert not hits, hits


def test_no_baby_wording_left():
    """광마 화면에 '아기'라는 표현이 남아 있지 않아야 합니다."""
    banned = ("아기",)
    hits = []
    for path in REPO.rglob("*"):
        if path.name == "test_characters.py":
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for word in banned:
            if word in text:
                hits.append(f"{path.relative_to(REPO)}: {word}")
    assert not hits, hits


# ---------------------------------------------------------------- 창 모드
def test_find_browser_returns_existing_path():
    found = app_find_browser()
    if found is not None:
        name, path = found
        assert name in {"Edge", "Chrome", "Chromium"}
        assert Path(path).exists()


def test_open_app_window_passes_app_flags(tmp_path, monkeypatch):
    import app as app_module

    script = tmp_path / "fake-chrome"
    argv_log = tmp_path / "argv.txt"
    script.write_text(
        "#!/bin/sh\nprintf '%s\\n' \"$@\" > " + str(argv_log) + "\nsleep 0.2\n",
        encoding="utf-8",
    )
    script.chmod(0o755)
    monkeypatch.setattr(app_module, "find_browser", lambda: ("Chrome", str(script)))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))

    proc = app_module.open_app_window("http://127.0.0.1:5000")
    assert proc is not None
    proc.wait(timeout=5)
    args = argv_log.read_text(encoding="utf-8").splitlines()
    assert "--app=http://127.0.0.1:5000" in args
    assert "--window-size=1200,860" in args
    assert any(arg.startswith("--user-data-dir=") for arg in args)
    assert "--no-first-run" in args


def test_open_ui_none_mode_does_nothing():
    import app as app_module

    assert app_module.open_ui("http://127.0.0.1:9", "none") is None


def test_probe_server_returns_none_when_closed():
    import app as app_module

    assert app_module.probe_server("http://127.0.0.1:9", timeout=0.3) is None


def test_run_bat_is_ascii_crlf_and_runs_server_in_console():
    raw = (REPO / "run.bat").read_bytes()
    assert all(byte < 128 for byte in raw), "run.bat 은 순수 ASCII 여야 합니다"
    assert raw.count(b"\r\n") == raw.count(b"\n"), "run.bat 은 CRLF 여야 합니다"
    text = raw.decode("ascii")
    assert ".venv\\Scripts\\python.exe" in text
    assert "app.py" in text
    assert "pip install" in text
    assert "pause" in text, "서버가 끝나도 콘솔 창이 닫히지 않도록 pause 가 필요합니다"
    assert "if errorlevel 1 goto APPERROR" in text, "서버가 오류로 끝나면 창을 멈춰야 합니다"
    # pythonw.exe 나 start 로 띄우면 콘솔이 바로 닫혀 ERR_CONNECTION_REFUSED 를 볼 수 없다.
    assert "pythonw.exe" not in text, "pythonw.exe 로 백그라운드 실행하면 콘솔이 바로 닫힙니다"
    assert "start " not in text, "start 로 띄우지 말고 지금 콘솔 창에서 실행해야 합니다"
    assert 'start "" /b ' not in text, "start /b 로 백그라운드 실행하면 안 됩니다"
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.lower().startswith("echo"):
            assert ")" not in stripped, f"echo 줄의 ) 는 if 블록을 일찍 닫습니다: {stripped}"


def app_find_browser():
    import app as app_module

    return app_module.find_browser()
