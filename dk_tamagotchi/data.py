"""data/ 폴더의 .txt 파일을 학습 데이터로 읽고 준비한다.

코드를 고치지 않고 .txt 만 넣으면 그 소설을 먹고 자란다.
"""

from __future__ import annotations

import re
from pathlib import Path

import torch

from .tokenizer import JamoTokenizer

MAX_UPLOAD_BYTES = 8 * 1024 * 1024  # 8MB
DEFAULT_DATASET = "sample_novel.txt"


class DatasetError(ValueError):
    pass


def clean_text(text: str) -> str:
    """학습에 방해되는 잡음을 정리한다."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\ufeff", "")
    # 공백/빈 줄 정리 (단락 구분은 살린다)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def list_datasets(data_dir: Path) -> list[dict]:
    data_dir.mkdir(parents=True, exist_ok=True)
    items = []
    for path in sorted(data_dir.glob("*.txt")):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        items.append(
            {
                "name": path.name,
                "bytes": path.stat().st_size,
                "chars": len(text),
                "lines": text.count("\n") + 1,
                "preview": text.strip().split("\n")[0][:60],
            }
        )
    return items


def load_dataset(data_dir: Path, name: str) -> tuple[str, str]:
    """(파일명, 정리된 텍스트) 를 돌려준다."""
    safe = Path(name).name
    path = data_dir / safe
    if path.suffix.lower() != ".txt":
        raise DatasetError("`.txt` 파일만 학습할 수 있어요.")
    if not path.exists():
        raise DatasetError(f"`{safe}` 파일을 data/ 폴더에서 찾지 못했어요.")
    try:
        raw = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise DatasetError("UTF-8 로 저장된 .txt 파일이 필요해요.") from exc
    text = clean_text(raw)
    if len(text) < 200:
        raise DatasetError("학습하기에 글이 너무 짧아요. 200자 이상 넣어 주세요.")
    return safe, text


def decode_text_upload(
    filename: str, content: bytes, suffixes: tuple[str, ...] = (".txt",), max_bytes: int = MAX_UPLOAD_BYTES
) -> tuple[str, str]:
    """올린 파일을 (안전한 파일명, 글) 로. UTF-8 이 아니면 CP949 도 시도한다."""
    if len(content) > max_bytes:
        raise DatasetError(f"파일이 너무 커요 (최대 {max_bytes // (1024 * 1024)}MB).")
    name = Path(filename or "").name
    if Path(name).suffix.lower() not in suffixes:
        raise DatasetError(" ".join(f"`{s}`" for s in suffixes) + " 파일만 올릴 수 있어요.")
    name = re.sub(r"[^\w가-힣.\- ]", "_", name).strip() or "upload" + suffixes[0]
    for encoding in ("utf-8", "utf-8-sig", "cp949"):
        try:
            return name, content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise DatasetError("UTF-8(또는 CP949) 텍스트 파일이 필요해요.")


def save_upload(data_dir: Path, filename: str, content: bytes) -> dict:
    """웹 UI 로 올린 .txt 를 data/ 에 저장한다."""
    name, text = decode_text_upload(filename, content)
    if len(clean_text(text)) < 200:
        raise DatasetError("학습하기에 글이 너무 짧아요. 200자 이상 넣어 주세요.")
    data_dir.mkdir(parents=True, exist_ok=True)
    target = data_dir / name
    target.write_text(clean_text(text), encoding="utf-8")
    return {"name": target.name, "bytes": target.stat().st_size, "chars": len(text)}


def encode_dataset(text: str, tokenizer: JamoTokenizer) -> torch.Tensor:
    ids = tokenizer.encode(text)
    return torch.tensor(ids, dtype=torch.long)


def split_train_val(data: torch.Tensor, val_ratio: float = 0.02):
    """평가용으로 뒤쪽 일부를 떼어 둔다 (그래프의 검증 Loss)."""
    n = data.numel()
    if n < 1000 or val_ratio <= 0:
        return data, data
    cut = int(n * (1 - val_ratio))
    return data[:cut], data[cut:]
