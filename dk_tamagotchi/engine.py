"""다마고치 엔진: 학습 스텝 = 밥, Loss = 성장도.

백지 모델을 띄워 두고, 밥을 줄 때마다(100/500/1000 스텝) 조금씩 자란다.
Loss 가 내려가면 진화하고, 마일스톤마다 고정 질문 5개에 답한 모습을
`snapshots/interview.json` 에 남긴다.

v0.4 에서 더해진 것
  ♾️ 무한 연속 학습 — 켜 두면 50스텝씩 끊어 쉬면서 끝없이 배우고, 500스텝마다 자동 저장.
  ✍️ 가르치기 — 내가 쓴 문장을 `data/taught.txt` 에 쌓아 학습 데이터 뒤에 붙인다.
  🧠 똑똑한 모드 — 올라마 + 내 책장(RAG) 으로 대답한다 (백지 모드는 그대로).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import threading
import time
from pathlib import Path

import torch

from . import ollama as ollama_client
from . import web as web_client
from .bookshelf import Bookshelf
from .characters import (
    DEFAULT_SPECIES,
    find_species,
    normalize_species,
    species_list,
    theme_for,
)
from .data import (
    DEFAULT_DATASET,
    DatasetError,
    clean_text,
    decode_text_upload,
    encode_dataset,
    list_datasets,
    load_dataset,
    save_upload,
    split_train_val,
)
from .model import MiniGPT, ModelConfig, build_model
from .tokenizer import BOS_ID, PAD_ID, UNK_ID, JamoTokenizer

# 진화 단계 (Loss 기준, 위에서부터)
STAGES = [
    {
        "key": "egg",
        "emoji": "🥚",
        "name": "알",
        "min": 4.0,
        "max": 6.0,
        "desc": "아직 아무것도 몰라요. 밥을 주세요.",
    },
    {
        "key": "babble",
        "emoji": "🪶",
        "name": "옹알이",
        "min": 3.2,
        "max": 4.0,
        "desc": "자모를 하나씩 흉내 내기 시작했어요.",
    },
    {
        "key": "first_word",
        "emoji": "📜",
        "name": "첫 단어",
        "min": 2.6,
        "max": 3.2,
        "desc": "짧은 단어를 띄엄띄엄 말해요.",
    },
    {
        "key": "two_words",
        "emoji": "🗡️",
        "name": "두 단어",
        "min": 2.0,
        "max": 2.6,
        "desc": "두어 단어를 붙여 말해요.",
    },
    {
        "key": "sentence",
        "emoji": "⚔️",
        "name": "문장",
        "min": 1.6,
        "max": 2.0,
        "desc": "문장처럼 이어 말하기 시작했어요.",
    },
    {
        "key": "talk_back",
        "emoji": "👑",
        "name": "말대꾸",
        "min": 0.0,
        "max": 1.6,
        "desc": "이제 제법 말대꾸를 해요. (거의 외웠어요)",
    },
]

MILESTONES = [0, 100, 500, 1000, 2000, 5000, 10000, 20000, 50000, 100000]

INTERVIEW_QUESTIONS = ["안녕?", "배고파", "오늘 어때?", "넌 누구야?", "잘 자"]

TRAIN_BATCH = 16
TRAIN_BLOCK = 96
LEARNING_RATE = 1e-4
EMA_ALPHA = 0.02
INTERVIEW_TOKENS = 20
HISTORY_KEEP = 20000

# ♾️ 무한 연속 학습
CONTINUOUS_CHUNK = 50  # 한 묶음에 학습할 스텝 (묶음 사이에 쉬어 UI/API 에 숨을 준다)
CONTINUOUS_AUTOSAVE = 500  # 몇 스텝마다 체크포인트를 남길지
CONTINUOUS_YIELD = 0.08  # 묶음 사이 쉬는 시간(초)
AUTOSAVE_KEEP = 8  # 자동 저장본은 최근 몇 개만 남긴다
AUTOSAVE_LABEL = "무한학습"
AUTO_PREFIX = "auto_"  # 자동 저장 파일 이름 앞부분 (수동 저장과 구분)
ENDLESS_LOSS = 1.6  # 👑 말대꾸 도달 기준 — 이 아래로 가면 '무한 성장' 구간

TAUGHT_FILE = "taught.txt"  # 내가 가르친 말 모음 (data/ 아래)
CHAT_FILE = "chats.json"  # 채팅 기록 (내 PC 에만 남는다)
CHAT_KEEP = 200  # 채팅 기록 최대 보관 수


def stage_for(loss: float) -> dict:
    for stage in STAGES:
        if loss > stage["min"]:
            return stage
    return STAGES[-1]


def stage_progress(loss: float) -> dict:
    """현재 단계 안에서 다음 단계까지 얼마나 왔는지 0~1 로."""
    stage = stage_for(loss)
    span = max(stage["max"] - stage["min"], 1e-6)
    filled = min(max((stage["max"] - loss) / span, 0.0), 1.0)
    return {"stage": stage, "filled": round(filled, 4)}


class TamagotchiEngine:
    def __init__(self, root: Path, num_threads: int | None = None) -> None:
        self.root = Path(root)
        self.data_dir = self.root / "data"
        self.ckpt_dir = self.root / "checkpoints"
        self.snap_dir = self.root / "snapshots"
        for path in (self.data_dir, self.ckpt_dir, self.snap_dir):
            path.mkdir(parents=True, exist_ok=True)

        env_threads = os.environ.get("DK_NUM_THREADS", "").strip()
        default_threads = int(env_threads) if env_threads.isdigit() else min(
            4, os.cpu_count() or 1
        )
        self.num_threads = num_threads or default_threads
        torch.set_num_threads(max(1, self.num_threads))

        self.tokenizer = JamoTokenizer()
        self.cfg = ModelConfig(vocab_size=self.tokenizer.vocab_size)
        self.model = build_model(self.tokenizer.vocab_size).to("cpu")
        self.optimizer = torch.optim.AdamW(
            self.model.parameters(), lr=LEARNING_RATE, betas=(0.9, 0.95), weight_decay=0.01
        )

        self.lock = threading.RLock()
        self.model_lock = threading.Lock()

        self.dataset_name = DEFAULT_DATASET
        self.data: torch.Tensor = torch.zeros(1, dtype=torch.long)
        self.train_data: torch.Tensor = torch.zeros(1, dtype=torch.long)
        self.val_data: torch.Tensor = torch.zeros(1, dtype=torch.long)
        self.dataset_chars = 0
        self._base_text = ""
        self.taught_text = ""
        self.taught_path = self.data_dir / TAUGHT_FILE

        self.steps = 0
        self.loss = 0.0
        self.loss_ema = 0.0
        self.initial_loss = 0.0
        self.history: list[list[float]] = []
        self.pending = 0
        self.auto = False
        self.last_feed = 0.0
        self.milestones_done: set[int] = set()
        self.interview: dict = {"model": "백지", "created": None, "milestones": []}
        self.last_reply = ""
        self.last_prompt = ""
        self.character = DEFAULT_SPECIES
        self.training_now = False
        self.started_at = time.time()
        self._stop = threading.Event()
        self._worker: threading.Thread | None = None

        # ♾️ 무한 연속 학습 상태
        self.continuous = False
        self.continuous_chunks = 0
        self.continuous_steps = 0
        self.continuous_started_at = 0.0
        self.continuous_saved_steps = 0
        self.autosave_count = 0
        self.last_autosave_step = 0
        self._continuous_dirty = 0  # 다음 자동 저장까지 남은 스텝
        self._ckpt_cache: dict[str, tuple] = {}  # 체크포인트 목록 캐시 (매 폴링마다 .pt 를 열지 않게)
        self.endless_since: int | None = None
        self.endless_best: float | None = None

        # 🧠 두뇌 선택 (blank = 백지 GPT, smart = 올라마 + 내 책장)
        self.brain = "blank"
        self.ollama_model = ""
        self.web_search = False  # 🌐 똑똑한 모드에서 웹 검색 참고
        self.chat_log: list[dict] = []
        self.chat_path = self.root / CHAT_FILE
        self.bookshelf = Bookshelf(self.root / "books")
        self.bookshelf.ensure_starter(Path(__file__).resolve().parent.parent / "books")

        self._load_chat_log()
        self.load_dataset(self.dataset_name, keep_model=True)
        self._load_taught()
        self._restore_state()
        if not self.history:
            self._measure_initial_loss()
        if 0 not in self.milestones_done:
            self._run_interview(0)
        self.save_state()
        self._start_worker()

    # ------------------------------------------------------------------
    # 데이터
    def load_dataset(self, name: str, keep_model: bool = True) -> dict:
        safe, text = load_dataset(self.data_dir, name)
        with self.lock:
            self.dataset_name = safe
            self._base_text = text
            self._refresh_training_data()
            chars, tokens, combined_chars = len(text), int(self.data.numel()), self.dataset_chars
        return {
            "name": safe,
            "chars": chars,
            "tokens": tokens,
            "taught_chars": len(self.taught_text),
            "total_chars": combined_chars,
        }

    def _refresh_training_data(self) -> None:
        """기본 데이터 + 내가 가르친 말을 이어 붙여 학습 텐서를 다시 만든다.

        학습 도중에 불려도 되도록 lock 안에서만 부른다 (torch 텐서 교체는 원자적).
        """
        combined = self._base_text
        taught = self.taught_text.strip()
        if taught:
            combined = f"{combined}\n\n{taught}\n"
        ids = encode_dataset(combined, self.tokenizer)
        self.data = ids
        self.train_data, self.val_data = split_train_val(ids, 0.02)
        self.dataset_chars = len(combined)

    def _load_taught(self) -> None:
        """data/taught.txt (내가 가르친 말) 을 읽어 학습 데이터에 붙인다."""
        try:
            raw = self.taught_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return
        with self.lock:
            self.taught_text = raw
            if self._base_text:
                self._refresh_training_data()

    def teach(self, text: str, filename: str = "직접 쓴 문장") -> dict:
        """내가 쓴 문장(여러 줄 가능)을 가르친다 — 파일에 쌓고 바로 학습 데이터에 붙인다."""
        cleaned = clean_text(text or "")
        if len(cleaned.strip()) < 2:
            raise ValueError("가르칠 문장을 한 줄이라도 적어 주세요.")
        if len(cleaned) > 200_000:
            raise ValueError("한 번에 20만 자까지만 가르칠 수 있어요.")
        return self._append_taught(cleaned, filename)

    def teach_file(self, filename: str, content: bytes) -> dict:
        """올린 .txt/.md 의 줄들을 가르친다."""
        safe, text = decode_text_upload(filename, content, suffixes=(".txt", ".md"))
        cleaned = clean_text(text or "")
        if len(cleaned.strip()) < 2:
            raise ValueError("가르칠 내용이 비어 있어요.")
        return self._append_taught(cleaned, safe)

    def _append_taught(self, cleaned: str, source: str) -> dict:
        with self.lock:
            existing = self.taught_text
        combined = f"{existing.rstrip()}\n{cleaned}" if existing.strip() else cleaned
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            self.taught_path.write_text(combined, encoding="utf-8")
        except OSError as exc:
            raise ValueError(f"가르친 말을 저장하지 못했어요: {exc}") from exc
        added_lines = len([line for line in cleaned.splitlines() if line.strip()])
        with self.lock:
            self.taught_text = combined
            if self._base_text:
                self._refresh_training_data()
            info = self.taught_info_unlocked()
        return {"added_lines": added_lines, "source": source, **info}

    def taught_info_unlocked(self) -> dict:
        text = self.taught_text or ""
        lines = [line for line in text.splitlines() if line.strip()]
        with self.lock:
            tokens = int(self.data.numel())
            chars = self.dataset_chars
        return {
            "chars": len(text),
            "lines": len(lines),
            "recent": lines[-3:],
            "dataset_chars": chars,
            "dataset_tokens": tokens,
        }

    def taught_info(self) -> dict:
        return self.taught_info_unlocked()

    def clear_taught(self) -> dict:
        """가르친 말을 비운다 (백업 파일을 남기고 원래 데이터로 돌아간다)."""
        with self.lock:
            text = self.taught_text
        if not text.strip():
            return {"cleared": False, "chars": 0}
        backup = self.data_dir / f"{TAUGHT_FILE}.{int(time.time())}.bak"
        try:
            backup.write_text(text, encoding="utf-8")
            self.taught_path.unlink(missing_ok=True)
        except OSError as exc:
            raise ValueError(f"가르친 말을 비우지 못했어요: {exc}") from exc
        with self.lock:
            self.taught_text = ""
            if self._base_text:
                self._refresh_training_data()
        return {"cleared": True, "backup": backup.name, "chars": 0}

    def upload_dataset(self, filename: str, content: bytes) -> dict:
        info = save_upload(self.data_dir, filename, content)
        return self.load_dataset(info["name"])

    def datasets(self) -> list[dict]:
        return list_datasets(self.data_dir)

    # ------------------------------------------------------------------
    # 학습
    def _start_worker(self) -> None:
        if self._worker and self._worker.is_alive():
            return
        self._stop.clear()
        self._worker = threading.Thread(target=self._loop, name="dk-tamagotchi", daemon=True)
        self._worker.start()

    def close(self) -> None:
        """서버 종료 직전: 무한 학습 중이었다면 체크포인트를 남기고 워커를 멈춘다."""
        with self.lock:
            was_continuous = self.continuous
            self.continuous = False
        if was_continuous:
            try:
                self.save_checkpoint(label=f"{AUTOSAVE_LABEL} 종료 {self.steps}스텝", prefix=AUTO_PREFIX)
                self._prune_autosaves()
            except Exception as exc:
                print(f"[engine] 종료 저장 실패: {exc}", flush=True)
        self._stop.set()
        self.save_state()
        if self._worker and self._worker.is_alive():
            self._worker.join(timeout=2.0)

    def _loop(self) -> None:
        since_save = 0
        while not self._stop.is_set():
            with self.lock:
                running_continuous = self.continuous
            if running_continuous:
                # ♾️ 무한 학습: 한 묶음(기본 50스텝)만 달리고 잠깐 쉬어 UI/API 에 숨을 준다
                finished = self._continuous_chunk()
                for milestone in finished:
                    self._run_interview(milestone)
                self._stop.wait(CONTINUOUS_YIELD)
                continue

            do_step = False
            with self.lock:
                if self.pending > 0 or self.auto:
                    do_step = True
            if do_step:
                try:
                    finished = self.train_step()
                except Exception as exc:  # 학습 중 예외로 서버가 죽지 않게
                    with self.lock:
                        self.auto = False
                    print(f"[engine] 학습 실패: {exc}", flush=True)
                    finished = []
                else:
                    with self.lock:
                        # 스텝을 마친 뒤에 대기열을 줄여서 pending==0 이 '완전히 끝남'을 뜻하게 한다
                        if self.pending > 0:
                            self.pending -= 1
                for milestone in finished:
                    self._run_interview(milestone)
                since_save += 1
                if since_save >= 20:
                    since_save = 0
                    self.save_state()
            else:
                self._stop.wait(0.03)

    # ------------------------------------------------------------------
    # ♾️ 무한 연속 학습
    def _continuous_chunk(self) -> list[int]:
        """한 묶음(CONTINUOUS_CHUNK) 만큼 학습한다. 완료한 마일스톤 목록을 돌려준다."""
        finished: list[int] = []
        done = 0
        need_save = False
        while done < CONTINUOUS_CHUNK and not self._stop.is_set():
            with self.lock:
                if not self.continuous:
                    break
            try:
                finished.extend(self.train_step())
            except Exception as exc:
                with self.lock:
                    self.continuous = False
                    self.auto = False
                print(f"[engine] 무한 학습 실패: {exc}", flush=True)
                break
            done += 1
            with self.lock:
                self.continuous_steps += 1
                self._continuous_dirty += 1
                if self._continuous_dirty >= CONTINUOUS_AUTOSAVE:
                    self._continuous_dirty = 0
                    need_save = True
        if done:
            with self.lock:
                self.continuous_chunks += 1
                steps = self.steps
            if need_save:
                try:
                    self.save_checkpoint(label=f"{AUTOSAVE_LABEL} {steps}스텝", prefix=AUTO_PREFIX)
                except Exception as exc:  # 저장이 실패해도 학습은 계속
                    print(f"[engine] 자동 저장 실패: {exc}", flush=True)
                else:
                    with self.lock:
                        self.autosave_count += 1
                        self.last_autosave_step = steps
                    self._prune_autosaves()
        return finished

    def set_continuous(self, on: bool) -> dict:
        """♾️ 무한 학습 켜기/끄기. 끌 때는 지금 상태를 체크포인트로 남긴다."""
        on = bool(on)
        saved = None
        with self.lock:
            was_on = self.continuous
            self.continuous = on
            if on and not was_on:
                self.auto = False  # 한 번에 하나의 학습기만 돌린다
                self.continuous_started_at = time.time()
                self.continuous_steps = 0
                self.continuous_chunks = 0
                self._continuous_dirty = 0
                self.last_feed = time.time()
        if was_on and not on:
            try:
                saved = self.save_checkpoint(label=f"{AUTOSAVE_LABEL} 정지 {self.steps}스텝", prefix=AUTO_PREFIX)
                with self.lock:
                    self.autosave_count += 1
                    self.last_autosave_step = self.steps
            except Exception as exc:
                print(f"[engine] 정지 저장 실패: {exc}", flush=True)
            else:
                self._prune_autosaves()
            with self.lock:
                self.continuous_started_at = 0.0
                self._continuous_dirty = 0
            self.save_state()
        return {"on": on, "saved": saved, **self.continuous_status()}

    def continuous_status(self) -> dict:
        with self.lock:
            elapsed = time.time() - self.continuous_started_at if self.continuous_started_at else 0.0
            steps = self.continuous_steps
            rate = round(steps / (elapsed / 60), 1) if elapsed > 5 else 0.0
            return {
                "on": self.continuous,
                "chunk": CONTINUOUS_CHUNK,
                "autosave_every": CONTINUOUS_AUTOSAVE,
                "chunks": self.continuous_chunks,
                "steps": steps,
                "elapsed_s": int(elapsed),
                "steps_per_min": rate,
                "autosaves": self.autosave_count,
                "last_autosave_step": self.last_autosave_step,
                "stage": stage_for(self.loss_ema or self.loss)["key"],
                "endless": self.endless_since is not None,
            }

    def _prune_autosaves(self, keep: int = AUTOSAVE_KEEP) -> list[str]:
        """자동 저장본이 너무 쌓이지 않게 오래된 것만 지운다 (수동 저장은 건드리지 않는다).

        파일 이름이 `auto_step000500_...` 처럼 스텝 순서로 정렬되므로
        무거운 .pt 를 열어 보지 않고 이름만으로 골라낸다.
        """
        autos = sorted(self.ckpt_dir.glob(f"{AUTO_PREFIX}*.pt"))
        removed = []
        for path in autos[:-keep] if keep > 0 else autos:
            try:
                path.unlink()
                removed.append(path.name)
            except OSError:
                continue
        return removed

    def _batch(self) -> tuple[torch.Tensor, torch.Tensor]:
        block = min(TRAIN_BLOCK, self.model.cfg.block_size)
        data = self.train_data
        if data.numel() <= block + 1:
            raise DatasetError("데이터가 너무 짧아요.")
        max_start = data.numel() - block - 1
        starts = torch.randint(0, max_start, (TRAIN_BATCH,))
        x = torch.stack([data[s : s + block] for s in starts])
        y = torch.stack([data[s + 1 : s + block + 1] for s in starts])
        return x, y

    @torch.no_grad()
    def _measure_initial_loss(self) -> None:
        """태어난 직후의 Loss (약 ln(어휘수) 근처)."""
        with self.model_lock:
            self.model.eval()
            x, y = self._batch()
            _, loss = self.model(x, y)
            self.model.train()
        value = float(loss)
        with self.lock:
            self.loss = value
            self.loss_ema = value
            self.initial_loss = value
            self.history = [[0, round(value, 4), round(value, 4)]]

    def train_step(self) -> list[int]:
        """1 스텝 = 밥 한 숟갈. 완료한 마일스톤 목록을 돌려준다."""
        with self.model_lock:
            self.model.train()
            x, y = self._batch()
            _, loss = self.model(x, y)
            self.optimizer.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(self.model.parameters(), 1.0)
            self.optimizer.step()

        value = float(loss.detach())
        finished: list[int] = []
        with self.lock:
            self.steps += 1
            self.loss = value
            self.loss_ema = (
                value if self.loss_ema == 0 else (1 - EMA_ALPHA) * self.loss_ema + EMA_ALPHA * value
            )
            self.history.append([self.steps, round(value, 4), round(self.loss_ema, 4)])
            if len(self.history) > HISTORY_KEEP:
                self.history = self.history[-HISTORY_KEEP:]
            self._note_endless()
            for milestone in MILESTONES:
                if self.steps >= milestone and milestone not in self.milestones_done:
                    self.milestones_done.add(milestone)
                    finished.append(milestone)
        return finished

    def _note_endless(self) -> None:
        """👑 말대꾸(Loss < 1.6) 이후에도 계속 자라는 구간을 기록한다 (lock 안에서 부른다)."""
        value = self.loss_ema or self.loss
        if value <= 0:
            return
        if value < ENDLESS_LOSS:
            if self.endless_since is None:
                self.endless_since = self.steps
            self.endless_best = value if self.endless_best is None else min(self.endless_best, value)
        elif self.endless_since is None:
            self.endless_best = None

    def endless_info(self) -> dict:
        with self.lock:
            since = self.endless_since
            best = self.endless_best
            steps = self.steps
            loss_ema = self.loss_ema
        return {
            "reached": since is not None,
            "since_step": since,
            "best_loss": round(best, 4) if best else None,
            "steps_since": (steps - since) if since is not None else 0,
            "target": ENDLESS_LOSS,
            "loss": round(loss_ema, 4),
        }

    def feed(self, steps: int) -> dict:
        steps = int(max(1, min(steps, 20000)))
        with self.lock:
            self.pending = min(self.pending + steps, 50000)
            self.last_feed = time.time()
        return {"queued": self.pending, "steps": steps}

    def set_auto(self, on: bool) -> dict:
        with self.lock:
            self.auto = bool(on)
            if self.auto:
                self.last_feed = time.time()
        return {"auto_train": self.auto}

    # ------------------------------------------------------------------
    # 인터뷰 스냅샷
    def _run_interview(self, milestone: int) -> None:
        """마일스톤마다 같은 질문 5개를 greedy 로 물어 답을 저장한다.

        질문 5개를 한 번에 배치로 생성해 CPU 에서도 빠르게 끝난다.
        """
        from .tokenizer import BOS_ID, PAD_ID, UNK_ID

        encoded = [self.tokenizer.encode(q, add_bos=True) for q in INTERVIEW_QUESTIONS]
        width = max(len(ids) for ids in encoded)
        batch = torch.full((len(encoded), width), BOS_ID, dtype=torch.long)
        for row, ids in enumerate(encoded):
            batch[row, width - len(ids) :] = torch.tensor(ids)

        with self.model_lock:
            self.model.eval()
            torch.manual_seed(1234 + milestone)  # 같은 마일스톤은 같은 답 (재현 가능)
            out = self.model.generate(
                batch,
                max_new_tokens=INTERVIEW_TOKENS,
                temperature=0.85,
                top_k=40,
                repetition_penalty=1.05,
                ban_ids=(PAD_ID, BOS_ID, UNK_ID),
            )
            self.model.train()

        answers = []
        for row, question in enumerate(INTERVIEW_QUESTIONS):
            new_ids = out[row, width:].tolist()
            text = self.tokenizer.decode(new_ids).strip()
            answers.append({"q": question, "a": text or "…"})
        with self.lock:
            entry = {
                "step": milestone,
                "loss": round(self.loss_ema, 4),
                "stage": stage_for(self.loss_ema)["name"],
                "dataset": self.dataset_name,
                "answers": answers,
            }
            self.milestones_done.add(milestone)
            self.interview["milestones"] = [
                m for m in self.interview["milestones"] if m["step"] != milestone
            ] + [entry]
            self.interview["milestones"].sort(key=lambda m: m["step"])
            self.interview["created"] = time.strftime("%Y-%m-%d %H:%M:%S")
            self.snap_dir.mkdir(parents=True, exist_ok=True)
            (self.snap_dir / "interview.json").write_text(
                json.dumps(self.interview, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        self.save_checkpoint(label=f"milestone-{milestone}", with_optimizer=False)

    def interview_state(self) -> dict:
        with self.lock:
            return json.loads(json.dumps(self.interview, ensure_ascii=False))

    # ------------------------------------------------------------------
    # 말 걸기
    def chat(self, prompt: str, max_new_tokens: int = 32, temperature: float = 0.9,
             mode: str | None = None, model: str | None = None,
             history: list[dict] | None = None, web: bool | None = None) -> dict:
        """두뇌 선택에 따라 백지 모델 또는 똑똑한 모드(올라마+책장+웹)로 대답한다."""
        with self.lock:
            default = self.brain
            use_web = self.web_search if web is None else bool(web)
            turns = list(history) if history is not None else self._history_for_model()
        mode = (mode or default or "blank").strip().lower()
        prompt = (prompt or "").strip()[:2000]
        if not prompt:
            raise ValueError("말을 걸어 주세요.")
        user_entry = self._record_chat("user", prompt, mode)
        if mode == "smart":
            result = self.smart_chat(
                prompt,
                model=model,
                temperature=max(0.0, min(float(temperature), 1.5)),
                history=turns,
                use_web=use_web,
            )
        else:
            result = self._blank_chat(prompt, max_new_tokens, temperature, history=turns)
        text = result.get("reply") or result.get("error") or ""
        ai_entry = self._record_chat(
            "assistant",
            text,
            mode,
            model=result.get("model", ""),
            sources=list(dict.fromkeys(s["book"] for s in result.get("sources", []))),
            web=list(dict.fromkeys(w.get("title", "") for w in result.get("web_sources", []))),
            error=not result.get("ok", True),
            elapsed=result.get("elapsed_s"),
        )
        result["entries"] = [user_entry, ai_entry]
        return result

    def _history_for_model(self, turns: int = 6) -> list[dict]:
        """서버에 쌓인 대화를 역할/내용만 골라 모델에 넘길 형태로 (최근 몇 마디)."""
        with self.lock:
            recent = self.chat_log[-turns * 2 :]
        out = []
        for entry in recent:
            role = "user" if entry.get("role") == "user" else "assistant"
            text = str(entry.get("text") or "").strip()
            if text and not entry.get("error"):
                out.append({"role": role, "content": text[:1500]})
        return out

    def _blank_chat(self, prompt: str, max_new_tokens: int = 32, temperature: float = 0.9,
                    history: list[dict] | None = None) -> dict:
        prompt = (prompt or "").strip()[:300]
        if not prompt:
            raise ValueError("말을 걸어 주세요.")
        # 백지 모델도 앞뒤 대화를 이어 보도록 최근 몇 마디를 붙여 준다
        text = prompt
        if history:
            lines = []
            for item in history[-6:]:
                content = str(item.get("content") or "").strip()
                if not content:
                    continue
                prefix = "나:" if item.get("role") == "user" else "너:"
                lines.append(f"{prefix} {content[:120]}")
            if lines:
                text = "\n".join(lines + [f"나: {prompt}"])
        ids = self.tokenizer.encode(text, add_bos=True)
        limit = self.model.cfg.block_size - 8
        if len(ids) > limit:
            ids = ids[-limit:]
        max_new_tokens = int(max(4, min(max_new_tokens, 120)))
        with self.model_lock:
            self.model.eval()
            x = torch.tensor([ids], dtype=torch.long)
            out = self.model.generate(
                x,
                max_new_tokens=max_new_tokens,
                temperature=max(0.0, min(temperature, 1.5)),
                top_k=40,
                ban_ids=(PAD_ID, BOS_ID, UNK_ID),
            )
            self.model.train()
        new_ids = out[0, len(ids) :].tolist()
        frames = self.tokenizer.frames(new_ids)
        reply = self.tokenizer.decode(new_ids).strip()
        labels = [self.tokenizer.token(i).label for i in new_ids]
        with self.lock:
            self.last_reply = reply
            self.last_prompt = prompt
        return {
            "mode": "blank",
            "ok": True,
            "prompt": prompt,
            "reply": reply,
            "ids": new_ids,
            "labels": labels,
            "frames": frames,
            "sources": [],
            "web_sources": [],
            "books": [],
            "model": "dk-baby-gpt",
            "temperature": temperature,
        }

    # ------------------------------------------------------------------
    # 🧠 똑똑한 모드 — 올라마 + 내 책장(RAG) + (선택) 웹 검색
    def smart_chat(self, prompt: str, model: str | None = None, temperature: float = 0.6,
                   history: list[dict] | None = None, top_k: int = 3,
                   use_web: bool | None = None) -> dict:
        prompt = (prompt or "").strip()[:2000]
        if not prompt:
            raise ValueError("말을 걸어 주세요.")
        with self.lock:
            use_web = self.web_search if use_web is None else bool(use_web)
        context, hits = self.bookshelf.context(prompt, top_k=top_k)
        sources = [
            {"book": hit["book"], "score": hit["score"], "preview": hit["text"][:160]}
            for hit in hits
        ]
        books = sorted({hit["book"] for hit in hits})

        web_docs: list[dict] = []
        web_error = ""
        if use_web:
            try:
                web_docs = web_client.search(prompt, limit=2)
            except web_client.WebError as exc:
                web_error = exc.message
            except Exception as exc:  # 웹이 깨져도 대화는 계속
                web_error = f"웹 검색 중 문제가 있었어요: {exc}"

        system = ollama_client.SYSTEM_PROMPT
        if context:
            system += f"\n\n[내 책장 참고]\n{context}"
        else:
            system += "\n\n[내 책장 참고] 없음 — 책장에 관련 구절이 없으니 네가 아는 범위에서만 답해."
        if web_docs:
            system += f"\n\n[웹 참고 · 방금 검색]\n{web_client.context_block(web_docs)}"
        elif use_web:
            system += "\n\n[웹 참고] 검색 결과 없음."

        with self.lock:
            chosen = (model or self.ollama_model or "").strip()
        if not chosen:
            status = ollama_client.status()
            if not status.get("online") or not status.get("models"):
                return self._smart_failure(
                    prompt, status.get("message", ""), status.get("hint", ""),
                    sources, books, "", web_docs, web_error,
                )
            chosen = status["models"][0]["name"]
        try:
            result = ollama_client.chat(
                prompt,
                model=chosen,
                system=system,
                history=history,
                temperature=temperature,
            )
        except ollama_client.OllamaError as exc:
            return self._smart_failure(prompt, exc.message, exc.hint, sources, books, chosen,
                                       web_docs, web_error)
        with self.lock:
            self.last_reply = result["reply"]
            self.last_prompt = prompt
        return {
            "mode": "smart",
            "ok": True,
            "prompt": prompt,
            "reply": result["reply"],
            "ids": [],
            "labels": [],
            "frames": [],
            "sources": sources,
            "books": books,
            "web_sources": self._web_sources(web_docs),
            "web_error": web_error,
            "model": result.get("model") or chosen,
            "elapsed_s": result.get("elapsed_s", 0),
            "eval_count": result.get("eval_count", 0),
            "temperature": temperature,
        }

    @staticmethod
    def _web_sources(docs: list[dict]) -> list[dict]:
        return [
            {
                "title": doc["title"],
                "url": doc["url"],
                "source": doc["source"],
                "snippet": web_client.snippet(doc["text"]),
            }
            for doc in docs
        ]

    @classmethod
    def _smart_failure(cls, prompt: str, message: str, hint: str, sources: list[dict],
                       books: list[str], model: str, web_docs: list[dict] | None = None,
                       web_error: str = "") -> dict:
        """올라마가 없거나 느릴 때도 앱을 죽이지 않고 안내문을 돌려준다."""
        return {
            "mode": "smart",
            "ok": False,
            "prompt": prompt,
            "reply": "",
            "error": message or "올라마에 연결하지 못했어요.",
            "hint": hint,
            "ids": [],
            "labels": [],
            "frames": [],
            "sources": sources,
            "books": books,
            "web_sources": cls._web_sources(web_docs or []),
            "web_error": web_error,
            "model": model,
            "temperature": 0,
        }

    # ------------------------------------------------------------------
    # 🌐 웹 검색 토글 / 인터넷 자료 수집
    def set_web_search(self, on: bool) -> dict:
        with self.lock:
            self.web_search = bool(on)
        self.save_state()
        return {"web_search": self.web_search}

    def web_search_status(self) -> dict:
        with self.lock:
            return {"web_search": self.web_search, "brain": self.brain}

    def web_preview(self, target: str, limit: int = 1) -> dict:
        """저장 전에 무엇을 가져올지 미리 보여 준다 (저장은 하지 않는다)."""
        try:
            docs = web_client.collect(target, limit=limit)
        except web_client.WebError as exc:
            raise ValueError(f"{exc.message} {exc.hint}".strip()) from exc
        return {
            "target": target,
            "documents": [
                {
                    "title": doc["title"],
                    "url": doc["url"],
                    "source": doc["source"],
                    "chars": len(doc["text"]),
                    "snippet": web_client.snippet(doc["text"]),
                }
                for doc in docs
            ],
        }

    def web_learn(self, target: str, to_dataset: bool = True, to_books: bool = True,
                  limit: int = 1) -> dict:
        """키워드/주소에서 글을 가져와 학습 데이터와 내 책장에 넣는다."""
        if not to_dataset and not to_books:
            raise ValueError("`학습 데이터` 나 `내 책장` 중 하나는 골라 주세요.")
        try:
            docs = web_client.collect(target, limit=limit)
        except web_client.WebError as exc:
            raise ValueError(f"{exc.message} {exc.hint}".strip()) from exc
        text = web_client.document_text(docs)
        result: dict = {
            "target": target,
            "documents": [
                {
                    "title": doc["title"],
                    "url": doc["url"],
                    "source": doc["source"],
                    "chars": len(doc["text"]),
                    "snippet": web_client.snippet(doc["text"]),
                }
                for doc in docs
            ],
            "chars": len(text),
            "books": [],
            "taught": None,
        }
        if to_books:
            stamp = time.strftime("%Y%m%d_%H%M")
            name = f"web_{web_client.slugify(docs[0]['title'])}_{stamp}.txt"
            try:
                info = self.bookshelf.add_book(name, text.encode("utf-8"))
                result["books"].append(info)
            except Exception as exc:  # 책장 저장 실패가 학습까지 막지 않게
                result["books_error"] = str(exc)
        if to_dataset:
            header = f"인터넷 자료 · {docs[0]['title']} ({docs[0]['url']})"
            result["taught"] = self.teach(text, filename=header)
        self.save_state()
        return result

    # ------------------------------------------------------------------
    # 💬 채팅 기록 (내 PC 의 chats.json 에 남는다)
    def _load_chat_log(self) -> None:
        try:
            payload = json.loads(self.chat_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        if isinstance(payload, list):
            with self.lock:
                self.chat_log = [entry for entry in payload if isinstance(entry, dict)][-CHAT_KEEP:]

    def _save_chat_log(self) -> None:
        try:
            with self.lock:
                payload = json.dumps(self.chat_log[-CHAT_KEEP:], ensure_ascii=False)
            self.chat_path.write_text(payload, encoding="utf-8")
        except OSError:
            pass

    def _record_chat(self, role: str, text: str, mode: str, **extra) -> dict:
        entry = {
            "id": f"{int(time.time() * 1000)}-{len(self.chat_log)}",
            "role": role,
            "text": text or "",
            "mode": mode,
            "date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "ts": time.strftime("%H:%M"),
        }
        entry.update({key: value for key, value in extra.items() if value not in (None, "", [])})
        with self.lock:
            self.chat_log = (self.chat_log + [entry])[-CHAT_KEEP:]
        self._save_chat_log()
        return entry

    def chat_history(self, limit: int = CHAT_KEEP) -> dict:
        with self.lock:
            entries = list(self.chat_log)[-max(1, limit) :]
        return {"items": entries, "count": len(entries)}

    def clear_chat_history(self) -> dict:
        with self.lock:
            count = len(self.chat_log)
            self.chat_log = []
            self.last_reply = ""
            self.last_prompt = ""
        self._save_chat_log()
        return {"cleared": count}

    def set_brain(self, mode: str) -> dict:
        """🥚 백지 모드 ↔ 🧠 똑똑한 모드 전환 (저장돼 다음에 열어도 유지)."""
        raw = re.sub(r"[^0-9a-zA-Z가-힣]", "", (mode or "").lower())
        if raw.startswith("blank") or "백지" in raw or raw == "egg":
            mode = "blank"
        elif raw.startswith("smart") or "똑똑" in raw or "올라마" in raw or "ollama" in raw:
            mode = "smart"
        else:
            raise ValueError(f"없는 두뇌 모드예요: {mode}")
        with self.lock:
            self.brain = mode
        self.save_state()
        return {"brain": mode}

    def ollama_status(self) -> dict:
        status = ollama_client.status()
        with self.lock:
            selected = self.ollama_model
            brain = self.brain
        names = [m["name"] for m in status.get("models", [])]
        if selected and names and selected not in names:
            selected = ""
        return {
            **status,
            "selected": selected,
            "model": selected or status.get("model", ""),
            "brain": brain,
        }

    def set_ollama_model(self, name: str) -> dict:
        name = (name or "").strip()[:120]
        if name:
            status = ollama_client.status()
            names = [m["name"] for m in status.get("models", [])]
            if names and name not in names:
                raise ValueError(f"설치되지 않은 모델이에요: {name} (`ollama list` 로 확인해 주세요)")
        with self.lock:
            self.ollama_model = name
        self.save_state()
        return {"model": name}

    # ------------------------------------------------------------------
    # 체크포인트
    def save_checkpoint(self, label: str = "", with_optimizer: bool = True,
                        prefix: str = "") -> dict:
        with self.model_lock:
            model_state = {k: v.detach().clone() for k, v in self.model.state_dict().items()}
            opt_state = self.optimizer.state_dict() if with_optimizer else None
        with self.lock:
            name = f"{prefix}step{self.steps:06d}_{int(time.time())}.pt"
            payload = {
                "model": model_state,
                "optimizer": opt_state,
                "meta": {
                    "steps": self.steps,
                    "loss": self.loss,
                    "loss_ema": self.loss_ema,
                    "dataset": self.dataset_name,
                    "config": self.cfg.to_dict(),
                    "label": label,
                    "created": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "history": self.history[-2000:],
                },
            }
            path = self.ckpt_dir / name
            torch.save(payload, path)
            return {"name": name, "steps": self.steps, "loss": round(self.loss_ema, 4), "label": label}

    def list_checkpoints(self) -> list[dict]:
        items = []
        cache = getattr(self, "_ckpt_cache", None)
        if cache is None:
            cache = self._ckpt_cache = {}
        alive = set()
        for path in sorted(self.ckpt_dir.glob("*.pt"), reverse=True)[:60]:
            alive.add(path.name)
            try:
                stat = path.stat()
            except OSError:
                continue
            key = (stat.st_mtime_ns, stat.st_size)
            cached = cache.get(path.name)
            if cached is not None and cached[0] == key:
                meta = cached[1]  # 매 폴링(0.9초)마다 5MB 씩 읽지 않게 캐시
            else:
                try:
                    meta = torch.load(path, map_location="cpu", weights_only=False).get("meta", {})
                except Exception:
                    continue
                cache[path.name] = (key, meta)
            items.append(
                {
                    "name": path.name,
                    "steps": meta.get("steps", 0),
                    "loss": round(float(meta.get("loss_ema", 0.0)), 4),
                    "dataset": meta.get("dataset", "?"),
                    "label": meta.get("label", ""),
                    "created": meta.get("created", ""),
                    "size_mb": round(stat.st_size / 1e6, 2),
                }
            )
        for gone in [name for name in cache if name not in alive]:
            cache.pop(gone, None)
        items.sort(key=lambda item: int(item["steps"]), reverse=True)
        return items[:40]

    def load_checkpoint(self, name: str) -> dict:
        safe = Path(name).name
        path = self.ckpt_dir / safe
        if not path.exists():
            raise FileNotFoundError(f"체크포인트 `{safe}` 를 찾지 못했어요.")
        payload = torch.load(path, map_location="cpu", weights_only=False)
        meta = payload.get("meta", {})
        with self.model_lock:
            self.model.load_state_dict(payload["model"], strict=False)
            if payload.get("optimizer"):
                try:
                    self.optimizer.load_state_dict(payload["optimizer"])
                except (ValueError, KeyError):
                    pass
        with self.lock:
            self.steps = int(meta.get("steps", 0))
            self.loss = float(meta.get("loss", 0.0))
            self.loss_ema = float(meta.get("loss_ema", self.loss))
            self.initial_loss = self.initial_loss or self.loss_ema
            self.history = [[int(s), float(l), float(e)] for s, l, e in meta.get("history", [])]
            if not self.history:
                self.history = [[self.steps, round(self.loss, 4), round(self.loss_ema, 4)]]
            self.milestones_done = {m for m in MILESTONES if self.steps >= m}
            dataset = meta.get("dataset")
        if dataset and dataset != self.dataset_name:
            try:
                self.load_dataset(dataset, keep_model=True)
            except DatasetError:
                pass
        self.save_state()
        return {"name": safe, "steps": self.steps, "loss": round(self.loss_ema, 4)}

    def delete_checkpoint(self, name: str) -> dict:
        safe = Path(name).name
        path = self.ckpt_dir / safe
        if path.exists():
            path.unlink()
        return {"deleted": safe}

    # ------------------------------------------------------------------
    def reset(self) -> dict:
        """처음부터 다시 키우기: 알로 돌아간다."""
        with self.lock:
            self.auto = False
            self.pending = 0
            self.continuous = False
            self.continuous_started_at = 0.0
            self.continuous_steps = 0
            self.continuous_chunks = 0
            self._continuous_dirty = 0
        with self.model_lock:
            self.model = build_model(self.tokenizer.vocab_size)
            self.optimizer = torch.optim.AdamW(
                self.model.parameters(), lr=LEARNING_RATE, betas=(0.9, 0.95), weight_decay=0.01
            )
        with self.lock:
            self.steps = 0
            self.loss = 0.0
            self.loss_ema = 0.0
            self.history = []
            self.milestones_done = set()
            self.interview = {"model": "백지", "created": None, "milestones": []}
            self.last_reply = ""
            self.last_prompt = ""
            self.endless_since = None
            self.endless_best = None
        self._measure_initial_loss()
        self._run_interview(0)
        self.save_state()
        return {"ok": True, "initial_loss": round(self.initial_loss, 4)}

    # ------------------------------------------------------------------
    # 캐릭터(종) — 고른 캐릭터에 따라 무대 배경(theme)이 바뀐다
    def characters(self) -> list[dict]:
        return species_list()

    def set_character(self, key: str) -> dict:
        if find_species(key) is None:
            raise ValueError(f"없는 캐릭터예요: {key}")
        with self.lock:
            self.character = normalize_species(key)
        self.save_state()
        return {"species": self.character, **(find_species(self.character) or {})}

    def set_num_threads(self, n: int) -> dict:
        n = int(max(1, min(n, os.cpu_count() or 8)))
        with self.lock:
            self.num_threads = n
        torch.set_num_threads(n)
        self.save_state()
        return {"num_threads": n}

    # ------------------------------------------------------------------
    # 상태
    def mood(self) -> dict:
        with self.lock:
            busy = self.auto or self.continuous or self.pending > 0 or self.training_now
            idle = time.time() - (self.last_feed or self.started_at)
            improving = len(self.history) > 30 and (
                self.history[-1][2] < self.history[-30][2] - 0.005
            )
            loss = self.loss_ema
        if busy and improving:
            return {"key": "excited", "emoji": "🔥", "label": "신남", "line": "맛있다! 더 줘!"}
        if busy:
            return {"key": "eating", "emoji": "📚", "label": "공부 중", "line": "지금 공부 중이야..."}
        if loss > 4.0:
            return {"key": "hungry", "emoji": "🍖", "label": "배고파", "line": "밥 줘..."}
        if idle > 600:
            return {"key": "sleepy", "emoji": "😴", "label": "졸려", "line": "쿨쿨..."}
        return {"key": "calm", "emoji": "🙂", "label": "평온", "line": "기분 좋아"}

    def _history_for_ui(self, limit: int = 700) -> list[list[float]]:
        history = self.history
        if len(history) <= limit:
            return history
        stride = max(1, len(history) // limit)
        sampled = history[::stride]
        if sampled[-1] != history[-1]:
            sampled.append(history[-1])
        return sampled

    def state(self) -> dict:
        books = self.bookshelf.summary()  # 책장 파일은 lock 밖에서 읽는다 (큰 PDF 대비)
        with self.lock:
            loss = self.loss_ema or self.loss
            info = stage_progress(loss)
            stage = info["stage"]
            mood = self.mood()
            milestones = []
            for m in MILESTONES:
                entry = next(
                    (x for x in self.interview["milestones"] if x["step"] == m), None
                )
                milestones.append(
                    {
                        "step": m,
                        "done": m in self.milestones_done,
                        "loss": round(float(entry["loss"]), 3) if entry else None,
                        "stage": entry.get("stage") if entry else None,
                        "answers": entry["answers"] if entry else None,
                    }
                )
            data = {
                "steps": self.steps,
                "loss": round(self.loss, 4),
                "loss_smooth": round(self.loss_ema, 4),
                "initial_loss": round(self.initial_loss, 4),
                "stage": {
                    "key": stage["key"],
                    "emoji": stage["emoji"],
                    "name": stage["name"],
                    "desc": stage["desc"],
                    "index": STAGES.index(stage),
                },
                "stages": [
                    {"key": s["key"], "emoji": s["emoji"], "name": s["name"], "min": s["min"]}
                    for s in STAGES
                ],
                "progress": info["filled"],
                "mood": mood,
                "pending": self.pending,
                "auto_train": self.auto,
                "training": self.training_now,
                "history": self._history_for_ui(),
                "milestones": milestones,
                "dataset": self.dataset_name,
                "dataset_chars": self.dataset_chars,
                "dataset_tokens": int(self.data.numel()),
                "params": self.model.num_params(),
                "vocab_size": self.tokenizer.vocab_size,
                "block_size": self.model.cfg.block_size,
                "n_layer": self.model.cfg.n_layer,
                "n_head": self.model.cfg.n_head,
                "n_embd": self.model.cfg.n_embd,
                "num_threads": self.num_threads,
                "last_reply": self.last_reply,
                "last_prompt": self.last_prompt,
                "uptime_s": int(time.time() - self.started_at),
                "device": "cpu",
                "character": self.character,
                "character_theme": theme_for(self.character),
                "vocab": self.tokenizer.describe(),
                "brain": self.brain,
                "ollama_model": self.ollama_model,
                "web_search": self.web_search,
                "chat_count": len(self.chat_log),
                "continuous": self.continuous_status(),
                "endless": self.endless_info(),
                "taught": self.taught_info_unlocked(),
                "books": books,
            }
        data["checkpoints"] = self.list_checkpoints()
        return data

    # ------------------------------------------------------------------
    # 상태 저장/복구
    @property
    def state_path(self) -> Path:
        return self.root / "state.json"

    def save_state(self) -> None:
        try:
            with self.lock:
                payload = {
                    "steps": self.steps,
                    "loss": self.loss,
                    "loss_ema": self.loss_ema,
                    "initial_loss": self.initial_loss,
                    "dataset": self.dataset_name,
                    "character": self.character,
                "character_theme": theme_for(self.character),
                    "num_threads": self.num_threads,
                    "history": self.history[-2000:],
                    "milestones_done": sorted(self.milestones_done),
                    "brain": self.brain,
                    "ollama_model": self.ollama_model,
                    "web_search": self.web_search,
                    "endless_since": self.endless_since,
                    "endless_best": self.endless_best,
                    "taught_chars": len(self.taught_text),
                    "updated": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                latest = sorted(self.ckpt_dir.glob("*.pt"))
                payload["checkpoint"] = latest[-1].name if latest else None
            self.state_path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except OSError:
            pass

    def _restore_state(self) -> None:
        """지난번에 키우던 상태가 있으면 체크포인트에서 이어서 시작한다."""
        if not self.state_path.exists():
            return
        try:
            payload = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        ckpt = payload.get("checkpoint")
        saved_history = payload.get("history", [])
        if payload.get("character"):
            with self.lock:
                self.character = normalize_species(str(payload["character"]))
        with self.lock:
            if payload.get("brain") in ("blank", "smart"):
                self.brain = payload["brain"]
            if isinstance(payload.get("ollama_model"), str):
                self.ollama_model = payload["ollama_model"]
            if isinstance(payload.get("web_search"), bool):
                self.web_search = payload["web_search"]
            since = payload.get("endless_since")
            self.endless_since = int(since) if isinstance(since, (int, float)) else None
            best = payload.get("endless_best")
            self.endless_best = float(best) if isinstance(best, (int, float)) and best else None
        if ckpt and (self.ckpt_dir / ckpt).exists():
            try:
                self.load_checkpoint(ckpt)
                if saved_history:
                    with self.lock:
                        self.history = [[int(s), float(l), float(e)] for s, l, e in saved_history]
            except Exception:
                pass
            self._load_interview()
            return
        dataset = payload.get("dataset")
        if dataset:
            try:
                self.load_dataset(dataset, keep_model=True)
            except DatasetError:
                pass
        # 체크포인트 없이 state.json 만 있는 경우(=모델이 새로 태어남)에는
        # 옛 interview.json 을 그대로 보여 주면 다른 모델의 답이 남으므로 읽지 않는다.

    def _load_interview(self) -> None:
        path = self.snap_dir / "interview.json"
        if not path.exists():
            return
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        if isinstance(payload, dict) and "milestones" in payload:
            with self.lock:
                self.interview = payload
                self.milestones_done.update(
                    m["step"] for m in payload["milestones"] if m["step"] in MILESTONES
                )
