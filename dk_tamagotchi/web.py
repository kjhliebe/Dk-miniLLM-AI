"""인터넷 자료 수집 — 위키백과 검색 + 웹 페이지 본문 발췌.

무거운 크롤링 라이브러리 없이 표준 라이브러리(urllib + html.parser)만 쓴다.

  search("ESP32")          → 위키백과 문서 본문 몇 개 (한국어 → 영어 순)
  fetch("https://...")     → 그 페이지의 본문 글
  collect("ESP32")         → 위 두 가지를 알아서

가져온 글은 ① 백지 AI 학습 데이터(data/taught.txt)에 붙이거나
② 내 책장(books/)에 .txt 로 저장해 똑똑한 모드의 참고 자료로 쓸 수 있다.
"""

from __future__ import annotations

import ipaddress
import json
import os
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

USER_AGENT = "DK-Tamagotchi-AI/0.4 (personal local app; +https://github.com/kjhliebe/Dk-miniLLM-AI)"
TIMEOUT = 8.0
MAX_BYTES = 2 * 1024 * 1024  # 2MB
MAX_TEXT_CHARS = 15000
SNIPPET_CHARS = 300
WIKI_LANGS = ("ko", "en")

# 질문 꾸밈말 — 검색어에서 뻐린다 ("ESP32 PWM 핀 번호 알려줘" → "ESP32 PWM 핀 번호")
_QUESTION_WORDS = {
    "알려줘", "알려", "알려주세요", "줘", "주세요", "뭐야", "뭐지", "뭐에요", "무엇", "무슨",
    "어떻게", "어떤", "어떠", "왜", "언제", "어디", "어디에", "하는", "하는지", "한지", "좀",
    "그", "이", "저", "것", "거", "수", "있어", "있나요", "있을까", "인가요", "이야", "이에요",
    "해줘", "해주세요", "궁금해", "궁금한데", "대해", "대해서", "관해", "관해서", "정리", "설명",
    "알고", "싶어", "싶다", "나는", "너는", "나", "너", "내", "제", "우리", "혹시", "지금",
    "법", "찾는", "찾기", "하는법", "대한", "위한", "있을까요", "가르쳐", "가르쳐줘",
    "please", "what", "how", "why", "the", "a", "an", "is", "are", "to", "of", "and",
}
_JOSA = ("에서", "으로", "에게", "부터", "까지", "이랑", "한테", "께서", "보다", "처럼", "마다")

SKIP_TAGS = {
    "script", "style", "noscript", "svg", "iframe", "form", "nav", "footer", "header",
    "aside", "template", "button", "select", "option", "figure", "video", "audio",
}
BLOCK_TAGS = {
    "p", "div", "section", "article", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5",
    "h6", "tr", "td", "th", "blockquote", "pre", "br", "dd", "dt", "table",
}
SKIP_ATTR_WORDS = (
    "nav", "menu", "footer", "header", "sidebar", "comment", "share", "cookie",
    "banner", "advert", "promo", "related", "breadcrumb", "toolbar", "meta",
)


class WebError(ValueError):
    """사용자에게 그대로 보여 줄 수 있는 인터넷 자료 오류."""

    def __init__(self, message: str, hint: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint


# ---------------------------------------------------------------- HTTP
def is_url(text: str) -> bool:
    return bool(re.match(r"^\s*https?://", text or "", re.IGNORECASE))


def _allow_local() -> bool:
    """`DK_WEB_ALLOW_LOCAL=1` 이면 내 PC 주소도 허용 (테스트·로컬 개발용)."""
    return os.environ.get("DK_WEB_ALLOW_LOCAL", "").strip() in ("1", "true", "yes")


def _check_host(url: str) -> None:
    host = urllib.parse.urlparse(url).hostname or ""
    if not host:
        raise WebError("주소를 이해하지 못했어요.", "예: https://ko.wikipedia.org/wiki/ESP32")
    if _allow_local():
        return
    lowered = host.lower()
    if lowered in ("localhost", "localhost.localdomain") or lowered.endswith((".local", ".internal")):
        raise WebError("내 PC 안쪽 주소는 불러오지 않아요.", lowered)
    try:
        ip = ipaddress.ip_address(lowered)
    except ValueError:
        return
    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
        raise WebError("내 PC 안쪽 주소는 불러오지 않아요.", lowered)


def _http_get(url: str, timeout: float = TIMEOUT) -> tuple[bytes, str, str]:
    """(본문 bytes, charset, content-type). 실패는 WebError 로 바꾼다."""
    _check_host(url)
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
            "Accept-Language": "ko,en;q=0.8",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            content_type = response.headers.get_content_type() or ""
            body = response.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise WebError("그 주소에서 자료를 찾지 못했어요 (404).", url) from exc
        raise WebError(f"사이트가 {exc.code} 응답을 돌려줬어요.", url) from exc
    except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        raise WebError(
            "인터넷에 연결하지 못했어요. 네트워크와 주소를 확인해 주세요.",
            f"{url} · {reason}",
        ) from exc
    if len(body) > MAX_BYTES:
        raise WebError("자료가 너무 커요 (2MB까지 불러올 수 있어요).", url)
    return body, charset, content_type


def _decode(body: bytes, charset: str) -> str:
    for encoding in (charset, "utf-8", "cp949"):
        try:
            return body.decode(encoding, errors="replace")
        except LookupError:
            continue
    return body.decode("utf-8", errors="replace")


# ---------------------------------------------------------------- HTML → 글
class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title = ""
        self._skip_depth = 0
        self._in_title = False
        self._skip_stack: list[str] = []

    @staticmethod
    def _noisy(attrs) -> bool:
        for key, value in attrs:
            if key in ("class", "id") and value:
                lowered = str(value).lower()
                if any(word in lowered for word in SKIP_ATTR_WORDS):
                    return True
        return False

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag == "title":
            self._in_title = True
            return
        if tag in SKIP_TAGS or self._noisy(attrs):
            self._skip_stack.append(tag)
            self._skip_depth += 1
            return
        if tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_startendtag(self, tag, attrs):
        if tag.lower() in ("br", "hr"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag == "title":
            self._in_title = False
            return
        if self._skip_stack and self._skip_stack[-1] == tag:
            self._skip_stack.pop()
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
            return
        if self._skip_depth:
            return
        text = data.strip()
        if text:
            self.parts.append(text + " ")

    def text(self) -> str:
        raw = "".join(self.parts)
        raw = re.sub(r"[ \t\u00a0]+", " ", raw)
        lines = [line.strip() for line in raw.split("\n")]
        lines = [line for line in lines if len(line) >= 2]
        return "\n".join(lines)


def html_to_text(html: str) -> tuple[str, str]:
    parser = _TextExtractor()
    try:
        parser.feed(html)
    except Exception:  # 깨진 HTML 이어도 모은 만큼은 쓴다
        pass
    return parser.title.strip(), parser.text()


def _trim(text: str, limit: int = MAX_TEXT_CHARS) -> str:
    text = text.strip()
    return text if len(text) <= limit else text[:limit].rsplit("\n", 1)[0] + "\n…"


def snippet(text: str, length: int = SNIPPET_CHARS) -> str:
    flat = re.sub(r"\s+", " ", text or "").strip()
    return flat if len(flat) <= length else flat[:length].rstrip() + "…"


# ---------------------------------------------------------------- 위키백과
def _wiki_search(query: str, lang: str, limit: int, timeout: float) -> list[dict]:
    params = {
        "action": "query",
        "format": "json",
        "formatversion": "2",
        "generator": "search",
        "gsrsearch": query,
        "gsrlimit": str(max(1, min(limit, 5))),
        "gsrnamespace": "0",
        "prop": "extracts|info",
        "inprop": "url",
        "explaintext": "1",
        "exlimit": "max",
        "redirects": "1",
    }
    url = f"https://{lang}.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)
    body, charset, _ = _http_get(url, timeout=timeout)
    try:
        payload = json.loads(_decode(body, charset))
    except json.JSONDecodeError as exc:
        raise WebError("위키백과 응답을 이해하지 못했어요.", url) from exc
    pages = ((payload.get("query") or {}).get("pages")) or []
    if isinstance(pages, dict):  # formatversion=1 대비
        pages = list(pages.values())
    docs = []
    for page in sorted(pages, key=lambda p: p.get("index", 0)):
        text = (page.get("extract") or "").strip()
        if len(text) < 60:
            continue
        title = (page.get("title") or "").strip()
        docs.append(
            {
                "title": title,
                "url": page.get("fullurl") or f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(title)}",
                "text": _trim(text),
                "source": f"{lang}.wikipedia.org",
                "lang": lang,
            }
        )
    return docs


def clean_query(text: str) -> str:
    """질문에서 검색에 쓸 낱말만 남긴다."""
    words = re.findall(r"[0-9A-Za-z_]+|[가-힣]+", text or "")
    kept = []
    for word in words:
        lowered = word.lower()
        if lowered in _QUESTION_WORDS:
            continue
        if re.fullmatch(r"[가-힣]+", word):
            for suffix in _JOSA:
                if len(word) - len(suffix) >= 2 and word.endswith(suffix):
                    word = word[: -len(suffix)]
                    break
            if word in _QUESTION_WORDS:
                continue
        kept.append(word)
    return " ".join(kept).strip()


def query_variants(query: str) -> list[str]:
    """시도할 검색어: 깨끗한 말 → 뒤 낱말을 하나씩 뻐린 말 → 원문."""
    cleaned = clean_query(query)
    words = cleaned.split()
    variants: list[str] = []
    for count in range(len(words), 0, -1):
        candidate = " ".join(words[:count])
        if candidate and candidate not in variants:
            variants.append(candidate)
        if len(variants) >= 3:
            break
    raw = (query or "").strip()
    if raw and raw not in variants:
        variants.append(raw)
    return variants[:4]


def search(query: str, limit: int = 2, timeout: float = TIMEOUT, max_tries: int = 5) -> list[dict]:
    """키워드로 위키백과 문서 몇 개.

    한국어가 비면 영어로, 긴 질문이면 핵심 낱말만 남겨 다시 시도한다.
    """
    query = (query or "").strip()
    if not query:
        raise WebError("검색어를 넣어 주세요.")
    last_error: WebError | None = None
    terms = [w for w in clean_query(query).split() if len(w) >= 2]
    best: list[dict] | None = None
    best_score = -1
    tries = 0
    for variant in query_variants(query):
        for lang in WIKI_LANGS:
            if tries >= max_tries:
                break
            tries += 1
            try:
                docs = _wiki_search(variant, lang, limit, timeout)
            except WebError as exc:
                last_error = exc
                if "인터넷" in exc.message:  # 연결 문제면 더 시도하지 않는다
                    raise
                continue
            if not docs:
                continue
            # 문서 제목이 질문 낱말과 겹치면 더 좋은 후보로 본다
            score = max(
                sum(1 for term in terms if term.lower() in doc["title"].lower()) for doc in docs
            )
            if score > best_score:
                best, best_score = docs, score
            if best_score >= 1:  # 질문 낱말이 제목에 있으면 바로 채택
                return best
    if best is not None:
        return best
    if last_error is not None and "인터넷" in last_error.message:
        raise last_error
    raise WebError(
        f"위키백과에서 `{query}` 자료를 찾지 못했어요.",
        "핵심 낱말만 남겨 보세요 (예: `ESP32 PWM`). 페이지 주소(https://…)를 직접 넣어도 돼요.",
    )


# ---------------------------------------------------------------- 페이지
def fetch(url: str, timeout: float = TIMEOUT) -> dict:
    """페이지 주소 한 개의 본문 글."""
    url = (url or "").strip()
    if not is_url(url):
        raise WebError("`http://` 또는 `https://` 로 시작하는 주소를 넣어 주세요.")
    body, charset, content_type = _http_get(url, timeout=timeout)
    if content_type and content_type not in ("text/html", "application/xhtml+xml", "text/plain", "text/markdown"):
        raise WebError(f"글 페이지가 아니에요 ({content_type}).", url)
    raw = _decode(body, charset)
    if content_type.startswith("text/plain") or content_type == "text/markdown":
        title, text = urllib.parse.urlparse(url).path.rsplit("/", 1)[-1], raw
    else:
        title, text = html_to_text(raw)
    text = _trim(text)
    if len(text) < 120:
        raise WebError(
            "이 페이지에서 읽을 만한 글을 찾지 못했어요. (자바스크립트로 그리는 페이지는 어려워요)",
            url,
        )
    host = urllib.parse.urlparse(url).hostname or url
    return {
        "title": (title or host)[:120],
        "url": url,
        "text": text,
        "source": host,
        "lang": "",
    }


# ---------------------------------------------------------------- 묶어서
def collect(target: str, limit: int = 1, timeout: float = TIMEOUT) -> list[dict]:
    """키워드면 위키백과 검색, 주소면 그 페이지."""
    target = (target or "").strip()
    if not target:
        raise WebError("키워드나 주소를 넣어 주세요.")
    if is_url(target):
        return [fetch(target, timeout=timeout)]
    return search(target, limit=max(1, min(limit, 5)), timeout=timeout)


def slugify(text: str, fallback: str = "web") -> str:
    slug = re.sub(r"[^\w가-힣]+", "_", (text or "").strip()).strip("_")
    return (slug or fallback)[:40]


def document_text(docs: list[dict]) -> str:
    """저장용 한 덩어리 글 (제목·출처·수집일 + 본문)."""
    stamp = time.strftime("%Y-%m-%d %H:%M")
    blocks = []
    for doc in docs:
        blocks.append(
            f"# {doc['title']}\n출처: {doc['url']}\n수집: {stamp}\n\n{doc['text']}"
        )
    return "\n\n".join(blocks).strip() + "\n"


def context_block(docs: list[dict], limit_each: int = 700) -> str:
    """올라마 시스템 프롬프트에 넣을 웹 참고 블록."""
    lines = []
    for number, doc in enumerate(docs, start=1):
        text = doc["text"]
        if len(text) > limit_each:
            text = text[:limit_each].rsplit("\n", 1)[0] + " …"
        lines.append(f"[W{number}] {doc['title']} ({doc['source']})\n{text}")
    return "\n\n".join(lines)
