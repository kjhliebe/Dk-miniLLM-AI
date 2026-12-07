"""키우는 캐릭터(종) 목록 — v0.3.

세 캐릭터가 있고, 캐릭터마다 무대 배경(theme)이 따라 바뀐다.

    gwangma     광마 / 천마     → wuxia   (중원 달밤)
    red_dragon  레드 드래곤     → lair    (용암 레어)
    cat         냥이            → garden  (평화로운 정원)

화면(static/characters.js)이 이 목록을 참고해 그림을 그리고,
서버는 고른 종을 검증하고 state.json 에 남긴다.
"""

from __future__ import annotations

THEMES = {
    "wuxia": {
        "key": "wuxia",
        "label": "중원 달밤",
        "desc": "보름달과 기와지붕, 붉은 등불이 흔들리는 밤",
    },
    "lair": {
        "key": "lair",
        "label": "용암 레어",
        "desc": "바위 동굴 아래로 용암이 끓는 보물 창고",
    },
    "garden": {
        "key": "garden",
        "label": "평화로운 정원",
        "desc": "해 질 무렵, 반딧불이 도는 조용한 정원",
    },
}

SPECIES = [
    {
        "key": "gwangma",
        "name": "광마",
        "kind": "무협 · 천마",
        "emoji": "🗡️",
        "tagline": "붉은 안광, 광기의 미소",
        "theme": "wuxia",
        "lore": "흑색 도포를 휘날리며 검을 세우는 천마. 자랄수록 붉은 검기가 짙어진다.",
        "colors": {"fur": "#1d1b24", "accent": "#d7263d"},
    },
    {
        "key": "red_dragon",
        "name": "레드 드래곤",
        "kind": "용 · 화염",
        "emoji": "🐉",
        "tagline": "용암 레어의 작은 주인",
        "theme": "lair",
        "lore": "붉은 비늘과 뿔, 뿜어져 나오는 불꽃. 금화 더미 위에서 날개를 편다.",
        "colors": {"fur": "#b3261e", "accent": "#ff8a3d"},
    },
    {
        "key": "cat",
        "name": "냥이",
        "kind": "고양이",
        "emoji": "🐱",
        "tagline": "새침한데 자꾸 애교",
        "theme": "garden",
        "lore": "저녁 정원을 어슬렁거리는 고양이. 털빛은 살구빛, 눈은 호박빛.",
        "colors": {"fur": "#f0c896", "accent": "#e0a35c"},
    },
]

DEFAULT_SPECIES = "gwangma"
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


def theme_for(key: str | None) -> dict:
    species = find_species(normalize_species(key)) or SPECIES[0]
    return dict(THEMES[species["theme"]])


def theme_list() -> list[dict]:
    return [dict(t) for t in THEMES.values()]
