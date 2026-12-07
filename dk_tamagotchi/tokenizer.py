"""한글 자모 토크나이저.

한글 음절 하나를 초성/중성/종성 세 개의 토큰으로 쪼개고, 다시 조립한다.
어휘는 117개로 작게 유지한다 (자모 68 + 영문 26 + 숫자 10 + 문장부호/공백 8 + 특수 5).

    >>> tok = JamoTokenizer()
    >>> ids = tok.encode("안녕")
    >>> tok.decode(ids)
    '안녕'
    >>> [f["raw"] for f in tok.frames(tok.encode("안"))]
    ['ㅇ', 'ㅇㅏ', 'ㅇㅏㄴ']
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

PAD_ID = 0
UNK_ID = 1
BOS_ID = 2

CHOSUNG = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"  # 19
JUNGSUNG = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"  # 21
JONGSUNG = "ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ"  # 27
SYLLABLE_BASE = 0xAC00
SYLLABLE_LAST = 0xD7A3

# 문장부호/공백 (8)
PUNCT = [
    ("space", " "),
    ("newline", "\n"),
    ("period", "."),
    ("comma", ","),
    ("question", "?"),
    ("exclaim", "!"),
    ("tilde", "~"),
    ("apostrophe", "'"),
    ("quote", '"'),
    ("dash", "-"),
]

DIGITS = "0123456789"
LETTERS = "abcdefghijklmnopqrstuvwxyz"  # 영문은 소문자로 정규화한다


@dataclass(frozen=True)
class Token:
    """어휘 한 칸. kind 는 pad/unk/bos/cho/jung/jong/char 중 하나."""

    id: int
    kind: str
    symbol: str  # 화면 표시용 글자 (받침 없음 토큰은 빈 문자열)
    index: int = -1  # 자모일 때의 인덱스

    @property
    def label(self) -> str:
        """UI 디버그 뷰에서 쓰는 이름."""
        if self.kind == "jong" and self.symbol == "":
            return "받침없음"
        if self.kind == "pad":
            return "<pad>"
        if self.kind == "unk":
            return "<unk>"
        if self.kind == "bos":
            return "<bos>"
        return self.symbol


def compose(cho: int, jung: int, jong: int = 0) -> str:
    """초성/중성/종성 인덱스로 한글 음절 한 글자를 만든다."""
    return chr(SYLLABLE_BASE + (cho * 21 + jung) * 28 + jong)


def decompose(ch: str) -> tuple[int, int, int]:
    """한글 음절 한 글자를 (초성, 중성, 종성) 인덱스로 나눈다."""
    code = ord(ch) - SYLLABLE_BASE
    if code < 0 or code > SYLLABLE_LAST - SYLLABLE_BASE:
        raise ValueError(f"한글 음절이 아닙니다: {ch!r}")
    cho, rest = divmod(code, 21 * 28)
    jung, jong = divmod(rest, 28)
    return cho, jung, jong


class JamoTokenizer:
    """자모 단위로 읽고 쓰는 초경량 토크나이저."""

    def __init__(self) -> None:
        self.tokens: list[Token] = [
            Token(PAD_ID, "pad", ""),
            Token(UNK_ID, "unk", ""),
            Token(BOS_ID, "bos", ""),
        ]
        self.cho_ids: list[int] = []
        self.jung_ids: list[int] = []
        self.jong_ids: list[int] = []
        for idx, ch in enumerate(CHOSUNG):
            self.cho_ids.append(self._add("cho", ch, idx))
        for idx, ch in enumerate(JUNGSUNG):
            self.jung_ids.append(self._add("jung", ch, idx))
        for jong in range(28):
            symbol = "" if jong == 0 else JONGSUNG[jong - 1]
            # 종성 0번은 "받침 없음"을 명시하는 토큰이다. 조립할 때 종성이
            # 있는지 없는지 헷갈리지 않게 하려고 따로 둔다.
            self.jong_ids.append(self._add("jong", symbol, jong))
        self.char_ids: dict[str, int] = {}
        for _name, ch in PUNCT:
            self.char_ids[ch] = self._add("char", ch)
        for ch in DIGITS:
            self.char_ids[ch] = self._add("char", ch)
        for ch in LETTERS:
            self.char_ids[ch] = self._add("char", ch)
        # 호환 자모(ㄱ, ㅏ 처럼 홀로 쓰인 자모)는 초성/중성 토큰을 그대로 쓴다.
        self.single_jamo: dict[str, int] = {}
        for idx, ch in enumerate(CHOSUNG):
            self.single_jamo[ch] = self.cho_ids[idx]
        for idx, ch in enumerate(JUNGSUNG):
            self.single_jamo[ch] = self.jung_ids[idx]

    def _add(self, kind: str, symbol: str, index: int = -1) -> int:
        token = Token(len(self.tokens), kind, symbol, index)
        self.tokens.append(token)
        return token.id

    # ------------------------------------------------------------------
    @property
    def vocab_size(self) -> int:
        return len(self.tokens)

    def token(self, token_id: int) -> Token:
        return self.tokens[token_id]

    def encode(self, text: str, add_bos: bool = False) -> list[int]:
        """문자열을 토큰 id 목록으로 바꾼다. 모르는 글자는 UNK 가 된다."""
        ids: list[int] = [BOS_ID] if add_bos else []
        for ch in text:
            code = ord(ch)
            if SYLLABLE_BASE <= code <= SYLLABLE_LAST:
                cho, jung, jong = decompose(ch)
                ids.append(self.cho_ids[cho])
                ids.append(self.jung_ids[jung])
                ids.append(self.jong_ids[jong])
                continue
            if ch in self.single_jamo:
                ids.append(self.single_jamo[ch])
                continue
            key = ch.lower() if "A" <= ch <= "Z" else ch
            if key in self.char_ids:
                ids.append(self.char_ids[key])
            else:
                ids.append(UNK_ID)
        return ids

    def decode(self, ids: Iterable[int]) -> str:
        """토큰 id 목록을 다시 문자열로 조립한다."""
        return "".join(frame["char"] for frame in self._walk(ids))

    def frames(self, ids: Iterable[int]) -> list[dict]:
        """토큰 하나마다의 자모 조립 과정. UI 미리보기용.

        각 항목: {"i", "raw", "text", "char", "commit", "label"}
        - raw: 지금 조립 중인(또는 방금 완성한) 음절의 자모 문자열 ("ㅇㅏㄴ")
        - text: 여기까지 조립된 글자 ("안")
        - char: 이 토큰으로 완성된 글자 (없으면 빈 문자열)
        """
        return self._walk(ids)

    # ------------------------------------------------------------------
    def _walk(self, ids: Iterable[int]) -> list[dict]:
        out: list[str] = []
        frames: list[dict] = []
        buf: list[int | None] | None = None  # [cho, jung, jong]
        pending: list[str] = []  # 지금 음절의 자모들 ("ㅇ", "ㅏ", "ㄴ")

        def preview() -> str:
            if buf is None:
                return ""
            cho, jung, jong = buf
            if jung is None:
                return CHOSUNG[cho] if cho is not None else ""
            if cho is None:
                return JUNGSUNG[jung]
            return compose(cho, jung, jong or 0)

        def flush() -> str:
            """지금 버퍼를 한 글자로 완성해 돌려준다."""
            nonlocal buf
            if buf is None:
                return ""
            cho, jung, jong = buf
            buf = None
            if jung is None:
                return CHOSUNG[cho] if cho is not None else ""
            if cho is None:
                return JUNGSUNG[jung]
            return compose(cho, jung, jong or 0)

        for i, token_id in enumerate(ids):
            token = self.tokens[token_id]
            committed = ""

            if token.kind == "cho":
                if buf is not None:
                    committed = flush()
                buf = [token.index, None, None]
                pending = [CHOSUNG[token.index]]

            elif token.kind == "jung":
                if buf is None or buf[1] is not None:
                    committed = flush()
                    buf = [None, token.index, None]
                    pending = []
                else:
                    buf[1] = token.index
                pending.append(JUNGSUNG[token.index])

            elif token.kind == "jong":
                if buf is not None and buf[1] is not None and buf[2] is None:
                    if token.index == 0:
                        # 받침 없음: 여기서 음절이 끝난다
                        committed = flush()
                    else:
                        buf[2] = token.index
                        pending.append(JONGSUNG[token.index - 1])
                        committed = flush()
                else:
                    committed = flush()
                    if token.index != 0:
                        committed += JONGSUNG[token.index - 1]
                        pending = [JONGSUNG[token.index - 1]]
                    else:
                        pending = []

            elif token.kind == "char":
                committed = flush() + token.symbol
                pending = [token.symbol]

            elif token.kind == "unk":
                committed = flush() + "□"
                pending = ["□"]

            else:  # pad / bos
                committed = flush()
                pending = []

            if committed:
                out.append(committed)
            raw = "".join(pending)
            frames.append(
                {
                    "i": i,
                    "raw": raw,
                    "text": "".join(out) + preview(),
                    "char": committed,
                    "commit": bool(committed),
                    "label": token.label,
                }
            )
            if committed:
                pending = []

        # 입력이 끝났는데 아직 조립 중인 자모가 남아 있으면 그것도 내보낸다
        # (예: "ㄱㄴㄷ" 처럼 모음 없이 끝나는 문장)
        tail = flush()
        if tail:
            out.append(tail)
            frames.append(
                {
                    "i": len(frames),
                    "raw": "".join(pending),
                    "text": "".join(out),
                    "char": tail,
                    "commit": True,
                    "label": "끝",
                }
            )
        return frames

    # ------------------------------------------------------------------
    def describe(self) -> dict:
        """어휘 구성을 요약한다 (README/UI 표시용)."""
        counts: dict[str, int] = {}
        for token in self.tokens:
            counts[token.kind] = counts.get(token.kind, 0) + 1
        return {
            "vocab_size": self.vocab_size,
            "by_kind": counts,
            "cho": len(self.cho_ids),
            "jung": len(self.jung_ids),
            "jong": len(self.jong_ids),
        }

    def symbol_table(self) -> list[dict]:
        return [
            {"id": t.id, "label": t.label, "kind": t.kind, "symbol": t.symbol}
            for t in self.tokens
        ]


def decode_ids(tokenizer: JamoTokenizer, ids: Sequence[int]) -> str:
    return tokenizer.decode(ids)
