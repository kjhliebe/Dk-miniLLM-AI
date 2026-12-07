"""동숲 주민 캐릭터(종) API·정적 자산 테스트."""

import importlib
import json
import os
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from dk_tamagotchi import characters
from dk_tamagotchi.engine import TamagotchiEngine

REPO = Path(__file__).resolve().parent.parent
STATIC = REPO / "static"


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
    assert len(items) >= 5
    keys = [s["key"] for s in items]
    assert len(keys) == len(set(keys))
    assert characters.DEFAULT_SPECIES in keys
    for item in items:
        for field in ("key", "name", "kind", "emoji", "tagline", "colors"):
            assert item[field], f"{item['key']} 에 {field} 가 없어요"
        assert item["colors"]["fur"].startswith("#")


def test_normalize_and_find():
    assert characters.normalize_species("frog") == "frog"
    assert characters.normalize_species("dragon") == characters.DEFAULT_SPECIES
    assert characters.normalize_species(None) == characters.DEFAULT_SPECIES
    assert characters.find_species("dragon") is None
    assert characters.find_species("bear")["name"] == "곰돌"


def test_engine_rejects_unknown_species(home):
    engine = TamagotchiEngine(home)
    try:
        with pytest.raises(ValueError):
            engine.set_character("dragon")
    finally:
        engine.close()


# ---------------------------------------------------------------- API
def test_characters_endpoint(client):
    body = client.get("/api/characters").json()
    keys = [s["key"] for s in body["items"]]
    assert len(keys) >= 5
    assert body["current"] in keys
    assert client.get("/api/state").json()["character"] == body["current"]


def test_select_character_persists(client, home):
    res = client.post("/api/character", json={"species": "frog"})
    assert res.status_code == 200
    assert res.json()["species"] == "frog"
    assert client.get("/api/state").json()["character"] == "frog"
    saved = json.loads((home / "state.json").read_text(encoding="utf-8"))
    assert saved["character"] == "frog"


def test_character_survives_reset(client):
    client.post("/api/character", json={"species": "bear"})
    assert client.post("/api/reset").json()["ok"] is True
    state = client.get("/api/state").json()
    assert state["steps"] == 0
    assert state["character"] == "bear"


def test_select_unknown_character_is_400(client):
    res = client.post("/api/character", json={"species": "dragon"})
    assert res.status_code == 400
    assert "dragon" in res.json()["detail"]


# ---------------------------------------------------------------- 화면 자산
def test_character_art_covers_every_species_and_stage():
    js = (STATIC / "characters.js").read_text(encoding="utf-8")
    for key in characters.SPECIES_KEYS:
        assert f'{key}: {{' in js, f"{key} 그림이 없어요"
    for stage in ("egg", "babble", "first_word", "two_words", "sentence", "talk_back"):
        assert f'"{stage}"' in js
    # 종마다 알 무늬가 다르고, 단계마다 소품이 다릅니다
    for pattern in ("paw", "spots", "carrot", "honey", "lily"):
        assert f'pattern: "{pattern}"' in js
    for prop in ("shell", "scarf", "hat", "book", "mic"):
        assert f'prop: "{prop}"' in js
    # 기분 이모션
    for fx in ("note", "heart", "star", "drop", "sleep"):
        assert f'"{fx}"' in js


def test_page_has_village_scene_and_friend_picker():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert "stage-scene" in html
    assert "friend-pills" in html
    assert "cloud" in html and "hillNear" in html
    assert "mailbox" in html and "fence" in html
    assert "/static/characters.js" in html
    assert "v0.2" in html


def test_app_js_uses_character_library():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "DKCharacters" in js
    assert "charSVG(" in js
    assert "/api/character" in js
    assert "localStorage" in js


def test_characters_endpoint_matches_art_keys(client):
    art = (STATIC / "characters.js").read_text(encoding="utf-8")
    body = client.get("/api/characters").json()
    for item in body["items"]:
        assert f'{item["key"]}: {{' in art


def test_gallery_page(client):
    res = client.get("/gallery")
    assert res.status_code == 200
    assert "동숲 친구 도감" in res.text
    assert "/static/characters.js" in res.text
