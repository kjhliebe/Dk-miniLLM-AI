"""내 책장(RAG) 테스트 — 나누기 · 올리기 · 지우기 · 찾기 · PDF."""

import sys
from pathlib import Path

import pytest

from dk_tamagotchi.bookshelf import (
    BookError,
    Bookshelf,
    chunk_text,
    clean_book_text,
    query_terms,
    read_book_text,
)

REPO = Path(__file__).resolve().parent.parent
STARTER = REPO / "books" / "arduino_esp32_basics.txt"


@pytest.fixture()
def shelf(tmp_path):
    return Bookshelf(tmp_path / "books")


# ---------------------------------------------------------------- 기본 책
def test_starter_book_ships_with_repo():
    assert STARTER.exists(), "books/arduino_esp32_basics.txt 기본 책이 있어야 합니다"
    text = STARTER.read_text(encoding="utf-8")
    for word in ("ESP32", "PWM", "GPIO34", "I2C", "analogRead", "ledcAttach"):
        assert word in text, f"기본 책에 {word} 설명이 없어요"
    assert len(text) > 3000


def test_ensure_starter_copies_once_and_respects_delete(shelf):
    target = shelf.ensure_starter(REPO / "books")
    assert target is not None and target.exists()
    assert (shelf.dir / "arduino_esp32_basics.txt").exists()

    shelf.delete_book("arduino_esp32_basics.txt")
    assert shelf.ensure_starter(REPO / "books") is None, "지운 기본 책은 다시 살아나면 안 됩니다"
    assert not (shelf.dir / "arduino_esp32_basics.txt").exists()


# ---------------------------------------------------------------- 나누기
def test_chunk_text_keeps_every_character():
    text = "가나다라마바사 " * 120
    chunks = chunk_text(text, size=200, overlap=0)
    assert len(chunks) >= 3
    assert all(len(chunk) <= 220 for chunk in chunks)
    squeeze = lambda s: s.replace(" ", "").replace("\n", "")  # noqa: E731 - 공백만 정리하고 비교
    assert squeeze("".join(chunks)) == squeeze(clean_book_text(text))


def test_chunk_text_splits_long_lines_without_losing_text():
    long_line = "x" * 450
    chunks = chunk_text(long_line, size=200, overlap=50)
    assert sum(len(chunk) for chunk in chunks) == 450
    assert all(len(chunk) <= 200 for chunk in chunks)


def test_chunk_text_prefers_line_boundaries():
    text = "\n".join(f"{i}번째 줄입니다." for i in range(1, 61))
    chunks = chunk_text(text, size=200, overlap=40)
    assert len(chunks) > 1
    for chunk in chunks:
        assert not chunk.startswith(("째", "입니다")), chunk[:12]


def test_query_terms_weights_words_over_bigrams():
    weights = query_terms("ESP32 PWM")
    assert weights["esp32"] == 1.0
    assert weights["es"] == 0.5


# ---------------------------------------------------------------- 올리기/지우기
def test_add_list_and_delete_book(shelf):
    content = ("소금물 농도는 3%가 좋습니다. " * 5).encode("utf-8")
    info = shelf.add_book("내노트.md", content)
    assert info["name"] == "내노트.md"
    names = [b["name"] for b in shelf.list_books()]
    assert "내노트.md" in names
    summary = shelf.summary()
    assert summary["count"] == 1 and summary["chunks"] >= 1

    shelf.delete_book("내노트.md")
    assert shelf.list_books() == []


def test_duplicate_name_does_not_overwrite(shelf):
    first = shelf.add_book("note.txt", ("첫 번째 책 내용입니다. " * 5).encode("utf-8"))
    second = shelf.add_book("note.txt", ("두 번째 책 내용입니다. " * 5).encode("utf-8"))
    assert first["name"] == "note.txt"
    assert second["name"] == "note_2.txt"
    assert "첫 번째" in (shelf.dir / "note.txt").read_text(encoding="utf-8")


def test_bad_uploads_are_rejected(shelf):
    with pytest.raises(BookError):
        shelf.add_book("바이러스.exe", b"MZ....")
    with pytest.raises(BookError):
        shelf.add_book("빈파일.txt", b"   \n  ")
    with pytest.raises(BookError):
        shelf.add_book("큰파일.txt", b"a" * (21 * 1024 * 1024))
    with pytest.raises(BookError):
        shelf.delete_book("없는책.txt")


def test_cp949_file_is_read(shelf):
    text = "한글 메모입니다. " * 5
    shelf.add_book("옛날메모.txt", text.encode("cp949"))
    books = shelf.list_books()
    assert books[0]["name"] == "옛날메모.txt"
    assert books[0]["chars"] > 0
    assert not books[0]["error"]


# ---------------------------------------------------------------- 찾기
def test_search_finds_relevant_section(shelf):
    shelf.ensure_starter(REPO / "books")
    hits = shelf.search("딥슬립에서 깨우는 핀 RTC GPIO", top_k=3)
    assert hits, "기본 책에서 딥슬립 구절을 찾아야 합니다"
    assert hits[0]["book"] == "arduino_esp32_basics.txt"
    assert any("딥슬립" in hit["text"] for hit in hits)
    assert all(0 < hit["score"] for hit in hits)


def test_search_returns_empty_for_unrelated_query(shelf):
    shelf.ensure_starter(REPO / "books")
    assert shelf.search("김치찌개 끓이는 레시피") == []
    assert shelf.search("") == []


def test_context_marks_book_names(shelf):
    shelf.ensure_starter(REPO / "books")
    context, hits = shelf.context("PWM 밝기 조절 ledcWrite", top_k=2)
    assert "《arduino_esp32_basics.txt》" in context
    assert len(hits) <= 2


def test_index_rebuilds_when_book_added(shelf):
    shelf.ensure_starter(REPO / "books")
    assert len(shelf.search("마그마 콘크리트", top_k=3)) == 0
    shelf.add_book("화산.txt", ("마그마 콘크리트는 화산재와 시멘트를 섞어 만듭니다. " * 4).encode("utf-8"))
    hits = shelf.search("마그마 콘크리트", top_k=3)
    assert hits and hits[0]["book"] == "화산.txt"


# ---------------------------------------------------------------- PDF
def test_pdf_upload_is_indexed(shelf):
    reportlab = pytest.importorskip("reportlab", reason="PDF 생성 테스트는 reportlab 이 필요합니다")
    from io import BytesIO

    from reportlab.pdfgen import canvas

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.setFont("Helvetica", 12)
    pdf.drawString(60, 760, "ESP32 PWM uses the LEDC peripheral on channel 0.")
    pdf.drawString(60, 740, "Pin 18 is a safe GPIO for PWM output on DevKit V1.")
    pdf.save()

    info = shelf.add_book("manual.pdf", buffer.getvalue())
    assert info["name"] == "manual.pdf"
    assert info["chunks"] >= 1
    hits = shelf.search("LEDC PWM pin 18", top_k=3)
    assert hits and hits[0]["book"] == "manual.pdf"


def test_pdf_without_pypdf_gives_friendly_error(shelf, monkeypatch):
    target = shelf.dir / "스캔.pdf"
    target.write_bytes(b"%PDF-1.4 not really a pdf")
    monkeypatch.setitem(sys.modules, "pypdf", None)  # 설치 안 된 상황 흉내
    with pytest.raises(BookError) as exc:
        read_book_text(target)
    assert "pypdf" in str(exc.value)
