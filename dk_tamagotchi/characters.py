"""동물의 숲 주민 느낌 캐릭터(종) 목록.

화면(static/characters.js)이 이 목록을 참고해 그림을 그리고,
서버는 고른 종을 검증하고 state.json 에 남긴다.
"""

from __future__ import annotations

SPECIES = [
    {
        "key": "cat",
        "name": "냥이",
        "kind": "고양이",
        "emoji": "🐱",
        "tagline": "새침한데 자꾸 애교",
        "colors": {"fur": "#f7d9ad", "accent": "#ffb3c6"},
    },
    {
        "key": "dog",
        "name": "몽실",
        "kind": "강아지",
        "emoji": "🐶",
        "tagline": "꼬리 흔들며 반김",
        "colors": {"fur": "#f3e2ca", "accent": "#9fd8c6"},
    },
    {
        "key": "rabbit",
        "name": "토실",
        "kind": "토끼",
        "emoji": "🐰",
        "tagline": "깡충깡충 당근러버",
        "colors": {"fur": "#fdf6f1", "accent": "#ffc2d1"},
    },
    {
        "key": "bear",
        "name": "곰돌",
        "kind": "아기곰",
        "emoji": "🐻",
        "tagline": "느긋한 꿀단지",
        "colors": {"fur": "#e9c59b", "accent": "#ffd166"},
    },
    {
        "key": "frog",
        "name": "개굴",
        "kind": "개구리",
        "emoji": "🐸",
        "tagline": "연못의 말랑이",
        "colors": {"fur": "#a9e5a0", "accent": "#8fd4c1"},
    },
]

DEFAULT_SPECIES = "cat"
SPECIES_KEYS = [s["key"] for s in SPECIES]


def species_list() -> list[dict]:
    return [dict(s) for s in SPECIES]


def find_species(key: str) -> dict | None:
    for item in SPECIES:
        if item["key"] == key:
            return dict(item)
    return None


def normalize_species(key: str | None) -> str:
    return key if key in SPECIES_KEYS else DEFAULT_SPECIES
