"""웹 API 테스트 (FastAPI TestClient)."""

import importlib
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    home = tmp_path_factory.mktemp("dkh")
    (home / "data").mkdir()
    for name in ("sample_novel.txt", "sample_fishing.txt"):
        shutil.copy(REPO / "data" / name, home / "data" / name)
    import os

    os.environ["DK_HOME"] = str(home)
    import app as app_module

    importlib.reload(app_module)
    with TestClient(app_module.app) as test_client:
        yield test_client
    app_module.engine.close()
    os.environ.pop("DK_HOME", None)


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["ok"] is True


def test_index_page(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "DK-Tamagotchi-AI" in res.text
    assert "/static/app.js" in res.text


def test_state_shape(client):
    data = client.get("/api/state").json()
    for key in ("steps", "loss", "loss_smooth", "stage", "mood", "history", "milestones"):
        assert key in data
    assert data["stage"]["key"] == "egg"
    assert data["params"] > 100_000
    assert len(data["stages"]) == 6


def test_tokenize_endpoint(client):
    res = client.get("/api/tokenize", params={"text": "안"})
    body = res.json()
    assert body["vocab_size"] >= 80
    assert [f["raw"] for f in body["frames"]] == ["ㅇ", "ㅇㅏ", "ㅇㅏㄴ"]
    assert body["text"] == "안"


def test_vocab_endpoint(client):
    body = client.get("/api/vocab").json()
    assert body["vocab_size"] == body["describe"]["vocab_size"]
    assert len(body["tokens"]) == body["vocab_size"]


def test_datasets_endpoint(client):
    body = client.get("/api/datasets").json()
    names = [d["name"] for d in body["items"]]
    assert "sample_novel.txt" in names
    assert body["current"] == "sample_novel.txt"


def test_chat_endpoint(client):
    res = client.post("/api/chat", json={"prompt": "안녕?", "max_new_tokens": 8})
    assert res.status_code == 200
    body = res.json()
    assert body["prompt"] == "안녕?"
    assert isinstance(body["reply"], str)
    assert len(body["frames"]) >= 8


def test_chat_rejects_empty(client):
    res = client.post("/api/chat", json={"prompt": "   "})
    assert res.status_code == 400


def test_feed_and_checkpoint(client):
    assert client.post("/api/feed", json={"steps": 5}).json()["queued"] >= 1
    import time

    for _ in range(200):
        if client.get("/api/state").json()["pending"] == 0:
            break
        time.sleep(0.05)
    saved = client.post("/api/checkpoints/save", json={"label": "api-test"}).json()
    assert saved["name"].endswith(".pt")
    items = client.get("/api/checkpoints").json()["items"]
    assert any(i["name"] == saved["name"] for i in items)
    loaded = client.post("/api/checkpoints/load", json={"name": saved["name"]})
    assert loaded.status_code == 200


def test_dataset_select_and_settings(client):
    res = client.post("/api/datasets/select", json={"name": "sample_fishing.txt"})
    assert res.json()["name"] == "sample_fishing.txt"
    assert client.post("/api/settings", json={"num_threads": 2}).json()["num_threads"] == 2


def test_missing_dataset_is_400(client):
    res = client.post("/api/datasets/select", json={"name": "없는파일.txt"})
    assert res.status_code == 400


def test_auto_toggle(client):
    assert client.post("/api/auto", json={"on": True}).json()["auto_train"] is True
    assert client.post("/api/auto", json={"on": False}).json()["auto_train"] is False


def test_reset_endpoint(client):
    body = client.post("/api/reset").json()
    assert body["ok"] is True
    state = client.get("/api/state").json()
    assert state["steps"] == 0
    assert state["stage"]["key"] == "egg"
