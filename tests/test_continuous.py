"""♾️ 무한 연속 학습 · ✍️ 가르치기 테스트."""

import shutil
import time
from pathlib import Path

import pytest

from dk_tamagotchi import engine as engine_module
from dk_tamagotchi.engine import AUTOSAVE_LABEL, MILESTONES, TamagotchiEngine

REPO = Path(__file__).resolve().parent.parent


@pytest.fixture()
def engine(tmp_path):
    (tmp_path / "data").mkdir()
    for name in ("sample_novel.txt", "sample_fishing.txt"):
        shutil.copy(REPO / "data" / name, tmp_path / "data" / name)
    eng = TamagotchiEngine(tmp_path)
    yield eng
    eng.close()


def wait_for(predicate, limit_s=90):
    start = time.time()
    while not predicate():
        if time.time() - start > limit_s:
            raise TimeoutError("조건이 시간 안에 만족되지 않았습니다")
        time.sleep(0.05)


# ---------------------------------------------------------------- 무한 학습
def test_continuous_starts_off(engine):
    status = engine.continuous_status()
    assert status["on"] is False
    assert status["chunk"] == engine_module.CONTINUOUS_CHUNK
    assert status["autosave_every"] == engine_module.CONTINUOUS_AUTOSAVE
    state = engine.state()
    assert state["continuous"]["on"] is False
    assert state["endless"]["reached"] is False


def test_continuous_trains_and_saves_on_stop(engine):
    engine.set_continuous(True)
    wait_for(lambda: engine.steps >= engine_module.CONTINUOUS_CHUNK + 5)
    status = engine.continuous_status()
    assert status["on"] is True
    assert status["chunks"] >= 1
    assert status["steps"] >= engine_module.CONTINUOUS_CHUNK
    assert engine.state()["steps"] >= engine_module.CONTINUOUS_CHUNK

    off = engine.set_continuous(False)
    assert off["on"] is False
    assert off["saved"] is not None and off["saved"]["name"].endswith(".pt")
    labels = [item["label"] for item in engine.list_checkpoints()]
    assert any(label.startswith(AUTOSAVE_LABEL) for label in labels)


def test_pause_stops_training(engine):
    engine.set_continuous(True)
    wait_for(lambda: engine.steps >= 10)
    engine.set_continuous(False)
    stopped_at = engine.steps
    time.sleep(0.6)
    assert engine.steps <= stopped_at + 1, "끄면 곧바로 멈춰야 합니다"


def test_continuous_autosaves_periodically(engine, monkeypatch):
    monkeypatch.setattr(engine_module, "CONTINUOUS_CHUNK", 4)
    monkeypatch.setattr(engine_module, "CONTINUOUS_AUTOSAVE", 8)
    monkeypatch.setattr(engine_module, "CONTINUOUS_YIELD", 0.01)
    engine.set_continuous(True)
    wait_for(lambda: engine.continuous_status()["autosaves"] >= 1)
    status = engine.continuous_status()
    assert status["autosaves"] >= 1
    assert status["last_autosave_step"] >= 8
    engine.set_continuous(False)

    autos = [c for c in engine.list_checkpoints() if c["label"].startswith(AUTOSAVE_LABEL)]
    assert autos, "자동 저장본이 있어야 합니다"
    assert len(autos) <= engine_module.AUTOSAVE_KEEP + 1, "자동 저장본은 최근 것만 남깁니다"


def test_continuous_and_auto_do_not_fight(engine):
    engine.set_auto(True)
    engine.set_continuous(True)
    assert engine.state()["auto_train"] is False, "무한 학습을 켜면 자동 학습은 꺼집니다"
    engine.set_continuous(False)
    engine.set_auto(False)


def test_continuous_status_after_talk_back_keeps_counting(engine):
    with engine.lock:
        engine.steps = 3000
        engine.loss_ema = 1.4
        engine._note_endless()
    endless = engine.state()["endless"]
    assert endless["reached"] is True
    assert endless["since_step"] == 3000
    # 말대꾸 이후에도 스텝과 상태가 계속 갱신되는지
    engine.feed(2)
    wait_for(lambda: engine.steps >= 3002, limit_s=30)
    assert engine.state()["steps"] >= 3002


# ---------------------------------------------------------------- ✍️ 가르치기
def test_teach_appends_and_grows_training_data(engine):
    before = engine.state()
    result = engine.teach("우리 집 공유기 이름은 DK-HOME 이야.\n아이들 태블릿은 DK 홈보드로 써.")
    assert result["added_lines"] == 2
    assert result["chars"] > 0
    assert (engine.data_dir / "taught.txt").exists()

    after = engine.state()
    assert after["taught"]["lines"] == 2
    assert after["dataset_chars"] > before["dataset_chars"]
    assert after["taught"]["recent"][-1].startswith("아이들")


def test_teach_survives_restart(engine, tmp_path):
    engine.teach("이 문장은 다시 켜도 남아 있어야 해.")
    engine.close()
    again = TamagotchiEngine(tmp_path)
    try:
        state = again.state()
        assert state["taught"]["lines"] == 1
        assert state["dataset_chars"] > len("이 문장은 다시 켜도 남아 있어야 해.")
    finally:
        again.close()


def test_teach_rejects_blank(engine):
    with pytest.raises(ValueError):
        engine.teach("   \n  ")


def test_teach_file_and_clear(engine):
    result = engine.teach_file("메모.md", "첫 줄입니다.\n둘째 줄입니다.\n".encode("utf-8"))
    assert result["source"] == "메모.md"
    assert result["lines"] >= 2

    cleared = engine.clear_taught()
    assert cleared["cleared"] is True
    assert engine.state()["taught"]["chars"] == 0
    assert (engine.data_dir / cleared["backup"]).exists(), "지우기 전 내용은 백업으로 남깁니다"


def test_teach_file_rejects_binary(engine):
    with pytest.raises(ValueError):
        engine.teach_file("사진.txt", bytes(range(128, 256)) * 20)


# ---------------------------------------------------------------- 끝없는 마일스톤
def test_milestones_cover_endless_training():
    assert MILESTONES == sorted(MILESTONES)
    assert 20000 in MILESTONES and 50000 in MILESTONES and 100000 in MILESTONES
