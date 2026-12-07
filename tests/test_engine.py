"""엔진 통합 테스트: 밥 주기(학습) → Loss 감소 → 인터뷰/체크포인트 저장."""

import json
import shutil
from pathlib import Path

import pytest

from dk_tamagotchi.engine import (
    INTERVIEW_QUESTIONS,
    MILESTONES,
    TamagotchiEngine,
    stage_for,
)

REPO = Path(__file__).resolve().parent.parent


@pytest.fixture()
def engine(tmp_path):
    # data/ 만 복사한 임시 저장소에서 엔진을 돌린다
    (tmp_path / "data").mkdir()
    for name in ("sample_novel.txt", "sample_fishing.txt"):
        shutil.copy(REPO / "data" / name, tmp_path / "data" / name)
    eng = TamagotchiEngine(tmp_path)
    yield eng
    eng.close()


def wait_until_idle(eng, limit_s=90):
    import time

    start = time.time()
    while eng.pending > 0:
        if time.time() - start > limit_s:
            raise TimeoutError("학습이 끝나지 않았습니다")
        time.sleep(0.02)


def test_starts_as_an_egg(engine):
    state = engine.state()
    assert state["steps"] == 0
    assert state["stage"]["key"] == "egg"
    assert state["initial_loss"] > 4.0
    assert 100_000 <= state["params"] <= 500_000
    assert state["vocab_size"] >= 80


def test_milestone_zero_interview_is_saved(engine):
    path = engine.snap_dir / "interview.json"
    assert path.exists()
    payload = json.loads(path.read_text(encoding="utf-8"))
    first = payload["milestones"][0]
    assert first["step"] == 0
    assert [a["q"] for a in first["answers"]] == INTERVIEW_QUESTIONS
    assert all(a["a"] for a in first["answers"])


def test_feeding_decreases_loss(engine):
    engine.feed(60)
    wait_until_idle(engine)
    state = engine.state()
    assert state["steps"] == 60
    assert state["loss_smooth"] < state["initial_loss"]
    assert len(state["history"]) == 61
    assert state["history"][0][0] == 0
    assert state["history"][-1][0] == 60


def test_data_switch(engine):
    res = engine.load_dataset("sample_fishing.txt")
    assert res["name"] == "sample_fishing.txt"
    assert res["tokens"] > 1000
    assert engine.state()["dataset"] == "sample_fishing.txt"


def test_chat_returns_frames(engine):
    res = engine.chat("안녕?", max_new_tokens=8, temperature=0.8)
    assert isinstance(res["reply"], str)
    assert len(res["ids"]) == 8
    assert len(res["frames"]) >= 8
    assert res["frames"][-1]["text"].strip() == res["reply"]
    assert all("raw" in f and "char" in f for f in res["frames"])


def test_checkpoint_save_and_load(engine):
    engine.feed(20)
    wait_until_idle(engine)
    saved = engine.save_checkpoint(label="test")
    assert (engine.ckpt_dir / saved["name"]).exists()
    engine.feed(20)
    wait_until_idle(engine)
    assert engine.steps == 40
    engine.load_checkpoint(saved["name"])
    assert engine.steps == 20
    assert engine.list_checkpoints()[0]["steps"] >= 20


def test_reset_returns_to_egg(engine):
    engine.feed(20)
    wait_until_idle(engine)
    res = engine.reset()
    state = engine.state()
    assert res["ok"] is True
    assert state["steps"] == 0
    assert state["stage"]["key"] == "egg"
    assert state["history"][0][0] == 0


def test_auto_train_toggle(engine):
    assert engine.set_auto(True)["auto_train"] is True
    engine.set_auto(False)
    assert engine.state()["auto_train"] is False


def test_stage_thresholds():
    assert stage_for(4.5)["key"] == "egg"
    assert stage_for(3.5)["key"] == "babble"
    assert stage_for(2.9)["key"] == "first_word"
    assert stage_for(2.3)["key"] == "two_words"
    assert stage_for(1.8)["key"] == "sentence"
    assert stage_for(1.2)["key"] == "talk_back"


def test_milestones_are_ordered():
    assert MILESTONES == sorted(MILESTONES)
    assert 0 in MILESTONES and 5000 in MILESTONES
