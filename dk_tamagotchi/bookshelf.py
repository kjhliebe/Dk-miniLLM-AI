"""내 책장(RAG): books/ 폴더의 내 문서에서 질문과 가까운 구절을 찾아 준다.

무거운 라이브러리(sentence-transformers, faiss, chromadb …) 없이 순수 파이썬만 쓴다.
PDF 는 pypdf 가 있으면 읽고, 없으면 .txt/.md 만 다룬다(설치는 requirements.txt).

동작 방식
  1) 책을 600자 안팎의 구절(chunk)로 나눈다.
  2) 각 구절의 낱말 빈도(tf)로 색인을 만든다 (한글은 어절 + 2글자 조각).
  3) 질문 낱말의 희소도(idf)로 가중해 점수를 매기고, 점수가 높은 구절을 고른다.

이 정도만 해도 "ESP32 몇 번 핀이 PWM이야?" 같은 질문에 그 책의 해당 구절을
찾아 올라마 프롬프트에 넣어 줄 수 있다. CPU 미니PC에서도 밀리초 단위로 끝난다.
"""

from __future__ import annotations

import math
import re
import shutil
from collections import Counter
from pathlib import Path

BOOK_SUFFIXES = (".txt", ".md", ".pdf")
TEXT_SUFFIXES = (".txt", ".md")
MAX_BOOK_BYTES = 20 * 1024 * 1024  # 20MB
CHUNK_CHARS = 600
CHUNK_OVERLAP = 120
MAX_CHUNKS_PER_BOOK = 1500
STARTER_BOOK = "arduino_esp32_basics.txt"
STARTER_MARKER = ".starter_done"

_WORD_RE = re.compile(r"[0-9A-Za-z_]+|[가-힣]+")


class BookError(ValueError):
    """책장에서 생기는 사용자에게 보여 줄 수 있는 오류."""


# ---------------------------------------------------------------- 텍스트 읽기
def read_book_text(path: Path) -> str:
    """책 한 권의 본문. PDF 는 pypdf 로 뽑고, 나머지는 UTF-8/CP949 로 읽는다."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader  # 무거운 의존성 아님 (순수 파이썬)
        except ImportError as exc:  # pragma: no cover - 설치 안 된 환경
            raise BookError(
                "PDF 를 읽으려면 `pypdf` 가 필요해요. 터미널에서 "
                "`pip install pypdf` 를 실행하거나 .txt/.md 로 올려 주세요."
            ) from exc
        try:
            reader = PdfReader(str(path))
            pages = [(page.extract_text() or "") for page in reader.pages]
        except Exception as exc:  # 깨진 PDF
            raise BookError(f"`{path.name}` PDF 를 읽지 못했어요: {exc}") from exc
        return "\n\n".join(p.strip() for p in pages if p.strip())
    for encoding in ("utf-8", "utf-8-sig", "cp949"):
        try:
            return path.read_text(encoding=encoding)
        except (UnicodeDecodeError, LookupError):
            continue
    raise BookError(f"`{path.name}` 을 UTF-8 텍스트로 읽지 못했어요.")


def decode_uploaded_book(filename: str, content: bytes) -> str:
    """웹으로 올린 .txt/.md 본문을 글자로."""
    name = Path(filename or "").name
    suffix = Path(name).suffix.lower()
    if suffix not in BOOK_SUFFIXES:
        raise BookError("`.txt`, `.md`, `.pdf` 파일만 책장에 올릴 수 있어요.")
    if len(content) > MAX_BOOK_BYTES:
        raise BookError("파일이 너무 커요 (한 권당 최대 20MB).")
    if suffix == ".pdf":
        return ""  # PDF 는 파일로 저장한 뒤 read_book_text 로 뽑는다
    for encoding in ("utf-8", "utf-8-sig", "cp949"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise BookError("UTF-8(또는 CP949) 텍스트 파일이 필요해요.")


def clean_book_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\ufeff", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# ---------------------------------------------------------------- 구절 나누기
def chunk_text(text: str, size: int = CHUNK_CHARS, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """줄 경계를 지키면서 size 자 안팎의 구절로 나눈다 (앞 구절 꼬리를 살짝 겹친다)."""
    text = clean_book_text(text)
    if not text:
        return []
    size = max(120, int(size))
    overlap = max(0, min(int(overlap), size // 3))

    # 빈 줄로 문단을 나누고, 너무 긴 문단은 다시 줄 단위로 쪼갠다
    blocks: list[str] = []
    for paragraph in re.split(r"\n{2,}", text):
        paragraph = paragraph.strip("\n")
        if not paragraph.strip():
            continue
        if len(paragraph) <= size:
            blocks.append(paragraph)
            continue
        line_buffer: list[str] = []
        length = 0
        for line in paragraph.split("\n"):
            pieces = [line[i : i + size] for i in range(0, max(len(line), 1), size)]
            for piece in pieces:
                if line_buffer and length + len(piece) + 1 > size:
                    blocks.append("\n".join(line_buffer))
                    line_buffer, length = [], 0
                line_buffer.append(piece)
                length += len(piece) + 1
        if line_buffer:
            blocks.append("\n".join(line_buffer))

    chunks: list[str] = []
    buffer = ""
    for block in blocks:
        if len(buffer) + len(block) + 2 <= size:
            buffer = f"{buffer}\n\n{block}" if buffer else block
        else:
            tail = ""
            if buffer.strip():
                chunks.append(buffer.strip())
                if overlap:
                    tail = buffer.strip()[-overlap:]
                    cut = tail.find("\n")  # 단어 중간에서 시작하지 않게 줄 경계로 맞춘다
                    tail = tail[cut + 1 :] if cut >= 0 else ""
            buffer = f"{tail}\n{block}".strip() if tail else block
    if buffer.strip():
        chunks.append(buffer.strip())
    return [c for c in chunks if c.strip()]


def terms_of(text: str) -> list[str]:
    """낱말 + 한글/영문 2글자 조각 (조사·어미가 붙어도 겹치게)."""
    lowered = text.lower()
    out: list[str] = []
    for match in _WORD_RE.finditer(lowered):
        word = match.group(0)
        out.append(word)
        if len(word) >= 2:
            out.extend(word[i : i + 2] for i in range(len(word) - 1))
    return out


def query_terms(text: str) -> dict[str, float]:
    """질문 쪽 낱말 가중치: 낱말은 1.0, 2글자 조각은 0.5 (우연한 겹침을 줄인다)."""
    weights: dict[str, float] = {}
    for match in _WORD_RE.finditer(text.lower()):
        word = match.group(0)
        weights[word] = weights.get(word, 0.0) + 1.0
        if len(word) >= 2:
            for i in range(len(word) - 1):
                bigram = word[i : i + 2]
                weights[bigram] = weights.get(bigram, 0.0) + 0.5
    return weights


# ---------------------------------------------------------------- 책장
class Bookshelf:
    def __init__(self, books_dir: Path) -> None:
        self.dir = Path(books_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self._chunks: list[dict] = []
        self._signature: tuple | None = None
        self._stats: dict[str, dict] = {}

    # ------------------------------------------------------------ 기본
    def ensure_starter(self, source_dir: Path | None = None) -> Path | None:
        """처음 켤 때 쓸 기본 책 한 권을 넣어 둔다 (지운 책은 되살리지 않는다)."""
        marker = self.dir / STARTER_MARKER
        if marker.exists():
            return None
        source = None
        if source_dir is not None:
            candidate = Path(source_dir) / STARTER_BOOK
            if candidate.exists():
                source = candidate
        target = self.dir / STARTER_BOOK
        if source is not None and Path(source).resolve() != target.resolve():
            try:
                shutil.copyfile(source, target)
            except OSError:
                return None
        try:
            marker.write_text("starter book installed\n", encoding="utf-8")
        except OSError:
            pass
        return target if target.exists() else None

    def _files(self) -> list[Path]:
        items = [
            path
            for path in sorted(self.dir.iterdir())
            if path.is_file() and path.suffix.lower() in BOOK_SUFFIXES and not path.name.startswith(".")
        ]
        return items

    def _current_signature(self) -> tuple:
        signature = []
        for path in self._files():
            try:
                stat = path.stat()
            except OSError:
                continue
            signature.append((path.name, stat.st_mtime_ns, stat.st_size))
        return tuple(signature)

    # ------------------------------------------------------------ 색인
    def index(self) -> list[dict]:
        signature = self._current_signature()
        if signature == self._signature:
            return self._chunks
        chunks: list[dict] = []
        stats: dict[str, dict] = {}
        for path in self._files():
            try:
                raw = read_book_text(path)
            except BookError:
                stats[path.name] = {"name": path.name, "chars": 0, "chunks": 0, "error": True}
                continue
            text = clean_book_text(raw)
            pieces = chunk_text(text)[:MAX_CHUNKS_PER_BOOK]
            for i, piece in enumerate(pieces):
                tf = Counter(terms_of(piece))
                chunks.append(
                    {
                        "book": path.name,
                        "index": i,
                        "text": piece,
                        "tf": tf,
                        "chars": max(len(piece), 1),
                    }
                )
            stats[path.name] = {
                "name": path.name,
                "chars": len(text),
                "chunks": len(pieces),
                "error": False,
            }
        self._chunks = chunks
        self._stats = stats
        self._signature = signature
        return chunks

    def invalidate(self) -> None:
        self._signature = None

    # ------------------------------------------------------------ 목록/올리기/지우기
    def summary(self) -> dict:
        books = self.list_books()
        return {
            "count": len(books),
            "chunks": sum(b["chunks"] for b in books),
            "names": [b["name"] for b in books],
        }

    def list_books(self) -> list[dict]:
        self.index()
        items = []
        for path in self._files():
            stat = path.stat()
            info = self._stats.get(path.name, {})
            items.append(
                {
                    "name": path.name,
                    "suffix": path.suffix.lower(),
                    "bytes": stat.st_size,
                    "chars": info.get("chars", 0),
                    "chunks": info.get("chunks", 0),
                    "error": bool(info.get("error")),
                }
            )
        return items

    def _safe_name(self, filename: str) -> str:
        name = Path(filename or "").name
        name = re.sub(r"[^\w가-힣.\- ]", "_", name).strip() or "book.txt"
        if Path(name).suffix.lower() not in BOOK_SUFFIXES:
            raise BookError("`.txt`, `.md`, `.pdf` 파일만 책장에 올릴 수 있어요.")
        return name

    def add_book(self, filename: str, content: bytes) -> dict:
        name = self._safe_name(filename)
        text = decode_uploaded_book(name, content)
        if text.strip() == "" and Path(name).suffix.lower() != ".pdf":
            raise BookError("내용이 비어 있는 파일이에요.")
        if len(clean_book_text(text)) < 40 and Path(name).suffix.lower() != ".pdf":
            raise BookError("글이 너무 짧아요. 40자 이상 넣어 주세요.")
        self.dir.mkdir(parents=True, exist_ok=True)
        target = self.dir / name
        stem, suffix = target.stem, target.suffix
        counter = 2
        while target.exists():  # 같은 이름은 덮어쓰지 않고 옆에 둔다
            target = self.dir / f"{stem}_{counter}{suffix}"
            counter += 1
        try:
            target.write_bytes(content)
        except OSError as exc:
            raise BookError(f"파일을 저장하지 못했어요: {exc}") from exc
        if target.suffix.lower() == ".pdf":
            try:  # 읽히지 않는 PDF 는 남겨 두지 않는다
                if len(clean_book_text(read_book_text(target))) < 20:
                    raise BookError("PDF 에서 글자를 찾지 못했어요 (스캔 이미지 PDF는 지원하지 않아요).")
            except BookError:
                target.unlink(missing_ok=True)
                raise
        self.invalidate()
        self.index()
        return self._stats.get(target.name, {"name": target.name, "chars": len(text), "chunks": 0})

    def delete_book(self, filename: str) -> dict:
        name = Path(filename or "").name
        target = self.dir / name
        if not target.exists() or target.suffix.lower() not in BOOK_SUFFIXES:
            raise BookError(f"`{name}` 책을 책장에서 찾지 못했어요.")
        try:
            target.unlink()
        except OSError as exc:
            raise BookError(f"`{name}` 을 지우지 못했어요: {exc}") from exc
        self.invalidate()
        self._stats.pop(name, None)
        return {"deleted": name}

    # ------------------------------------------------------------ 찾기
    def search(self, query: str, top_k: int = 3) -> list[dict]:
        query = (query or "").strip()
        if not query:
            return []
        chunks = self.index()
        if not chunks:
            return []
        wanted = Counter(query_terms(query))
        if not wanted:
            return []
        total = len(chunks)
        df = Counter()
        for chunk in chunks:
            chunk_tf = chunk["tf"]
            for term in wanted:
                if term in chunk_tf:
                    df[term] += 1
        scored: list[tuple[float, dict]] = []
        for chunk in chunks:
            tf = chunk["tf"]
            score = 0.0
            for term, weight in wanted.items():
                count = tf.get(term, 0)
                if not count:
                    continue
                idf = math.log((total + 1) / (df[term] + 1)) + 1.0
                score += (1.0 + math.log(count)) * idf * (1.0 + 0.25 * (weight - 1))
            if score <= 0:
                continue
            # 긴 구절이 무조건 이기지 않게 길이로 조금 눌러 준다
            score /= 1.0 + math.log(chunk["chars"] / CHUNK_CHARS + 1.0)
            scored.append((score, chunk))
        if not scored:
            return []
        scored.sort(key=lambda pair: pair[0], reverse=True)
        best = scored[0][0]
        hits = []
        for score, chunk in scored[: max(1, top_k) * 3]:
            if score < best * 0.35:
                continue
            hits.append(
                {
                    "book": chunk["book"],
                    "index": chunk["index"],
                    "score": round(score, 3),
                    "text": chunk["text"],
                }
            )
            if len(hits) >= max(1, top_k):
                break
        return hits

    def context(self, query: str, top_k: int = 3) -> tuple[str, list[dict]]:
        """올라마 프롬프트에 넣을 참고 구절 글과, 참고한 책 목록."""
        hits = self.search(query, top_k=top_k)
        if not hits:
            return "", []
        lines = []
        for number, hit in enumerate(hits, start=1):
            lines.append(f"[{number}] 《{hit['book']}》\n{hit['text']}")
        return "\n\n".join(lines), hits
