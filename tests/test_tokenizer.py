"""자모 토크나이저 단위 테스트."""

import pytest

from dk_tamagotchi.tokenizer import (
    BOS_ID,
    CHOSUNG,
    JUNGSUNG,
    PAD_ID,
    UNK_ID,
    JamoTokenizer,
    compose,
    decompose,
)


@pytest.fixture(scope="module")
def tok():
    return JamoTokenizer()


def test_vocab_size_is_lightweight(tok):
    # 자모 68 + 영문 26 + 숫자 10 + 문장부호/공백 10 + 특수 3 = 117
    assert 80 <= tok.vocab_size <= 130
    info = tok.describe()
    assert info["cho"] == 19
    assert info["jung"] == 21
    assert info["jong"] == 28
    assert info["by_kind"]["jong"] == 28


def test_token_ids_are_unique(tok):
    symbols = [(t.kind, t.symbol) for t in tok.tokens]
    assert len(symbols) == len(set(symbols)) == tok.vocab_size


def test_decompose_and_compose():
    assert decompose("안") == (11, 0, 4)  # ㅇ, ㅏ, ㄴ
    assert compose(11, 0, 4) == "안"
    assert compose(*decompose("뷁")) == "뷁"
    assert decompose("가") == (0, 0, 0)
    assert compose(0, 0, 0) == "가"


def test_syllable_is_three_tokens(tok):
    ids = tok.encode("안")
    assert len(ids) == 3
    labels = [tok.token(i).label for i in ids]
    assert labels == ["ㅇ", "ㅏ", "ㄴ"]


@pytest.mark.parametrize(
    "text",
    [
        "안녕?",
        "오늘 날씨 어때?",
        "배고파",
        "동해 끝, 작은 항구 마을의 아침은 늘 소금 냄새로 시작되었다.",
        "ㅋㅋㅋ 진짜?",
        "ABC 123",
        "널 누구야?",
        "잘 자~",
        "그물을 내리는 일은 손이 아팠다.",
    ],
)
def test_roundtrip(tok, text):
    assert tok.decode(tok.encode(text)) == text.lower()


def test_assembly_frames_show_jamo_steps(tok):
    frames = tok.frames(tok.encode("안"))
    assert [f["raw"] for f in frames] == ["ㅇ", "ㅇㅏ", "ㅇㅏㄴ"]
    assert [f["text"] for f in frames] == ["ㅇ", "아", "안"]
    assert [f["char"] for f in frames] == ["", "", "안"]


def test_assembly_frame_text_is_prefix_of_final(tok):
    text = "바다가 조용했다."
    frames = tok.frames(tok.encode(text))
    final = tok.decode(tok.encode(text))
    committed = ""
    for frame in frames:
        committed += frame["char"]
        assert final.startswith(committed)
        # 미리보기는 완성 글자로 시작해야 한다 (자모 미리보기는 제외)
        assert frame["text"].startswith(committed)


def test_digits_and_punctuation(tok):
    text = '1234.,?!~\'"-'
    assert tok.decode(tok.encode(text)) == text


def test_unknown_character_becomes_unk(tok):
    ids = tok.encode("한☃글")
    assert UNK_ID in ids
    assert tok.decode(ids) == "한□글"


def test_standalone_jamo(tok):
    assert tok.decode(tok.encode("ㅋㅋㅋ")) == "ㅋㅋㅋ"
    assert tok.decode(tok.encode("ㅠㅠ")) == "ㅠㅠ"


def test_bos_and_pad(tok):
    ids = tok.encode("밥", add_bos=True)
    assert ids[0] == BOS_ID
    assert tok.decode([PAD_ID, BOS_ID]) == ""
    assert tok.token(PAD_ID).kind == "pad"


def test_jong_none_token_is_explicit(tok):
    # "아" 는 받침 없음 토큰까지 3개, "안" 과 구분된다
    a = [tok.token(i).label for i in tok.encode("아")]
    an = [tok.token(i).label for i in tok.encode("안")]
    assert a[2] == "받침없음"
    assert an[2] == "ㄴ"


def test_consonant_cluster(tok):
    text = "ㄱㄴㄷ"
    assert tok.decode(tok.encode(text)) == text


def test_symbols_match_source():
    assert CHOSUNG[11] == "ㅇ"
    assert JUNGSUNG[0] == "ㅏ"
