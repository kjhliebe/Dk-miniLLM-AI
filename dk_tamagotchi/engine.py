"""다마고치 엔진: 학습 스텝 = 밥, Loss = 성장도.

백지 모델을 띄워 두고, 밥을 줄 때마다(100/500/1000 스텝) 조금씩 자란다.
Loss 가 내려가면 진화하고, 마일스톤마다 고정 질문 5개에 답한 모습을
`snapshots/interview.json` 에 남긴다.
"""

from __future__ import annotations

import json
import os
import shutil
import threading
import time
from pathlib import Path

import torch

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

MILESTONES = [0, 100, 500, 1000, 2000, 5000, 10000]

INTERVIEW_QUESTIONS = ["안녕?", "배고파", "오늘 어때?", "넌 누구야?", "잘 자"]

TRAIN_BATCH = 16
TRAIN_BLOCK = 96
LEARNING_RATE = 1e-4
EMA_ALPHA = 0.02
INTERVIEW_TOKENS = 20
HISTORY_KEEP = 20000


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

        self.load_dataset(self.dataset_name, keep_model=True)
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
        ids = encode_dataset(text, self.tokenizer)
        with self.lock:
            self.dataset_name = safe
            self.data = ids
            self.train_data, self.val_data = split_train_val(ids, 0.02)
            self.dataset_chars = len(text)
        return {
            "name": safe,
            "chars": len(text),
            "tokens": int(ids.numel()),
        }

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
        self._stop.set()
        self.save_state()
        if self._worker and self._worker.is_alive():
            self._worker.join(timeout=2.0)

    def _loop(self) -> None:
        since_save = 0
        while not self._stop.is_set():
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
            for milestone in MILESTONES:
                if self.steps >= milestone and milestone not in self.milestones_done:
                    self.milestones_done.add(milestone)
                    finished.append(milestone)
        return finished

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
    def chat(self, prompt: str, max_new_tokens: int = 32, temperature: float = 0.9) -> dict:
        prompt = (prompt or "").strip()[:300]
        if not prompt:
            raise ValueError("말을 걸어 주세요.")
        ids = self.tokenizer.encode(prompt, add_bos=True)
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
            "prompt": prompt,
            "reply": reply,
            "ids": new_ids,
            "labels": labels,
            "frames": frames,
            "temperature": temperature,
        }

    # ------------------------------------------------------------------
    # 체크포인트
    def save_checkpoint(self, label: str = "", with_optimizer: bool = True) -> dict:
        with self.model_lock:
            model_state = {k: v.detach().clone() for k, v in self.model.state_dict().items()}
            opt_state = self.optimizer.state_dict() if with_optimizer else None
        with self.lock:
            name = f"step{self.steps:06d}_{int(time.time())}.pt"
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
        for path in sorted(self.ckpt_dir.glob("*.pt"), reverse=True):
            try:
                payload = torch.load(path, map_location="cpu", weights_only=False)
                meta = payload.get("meta", {})
            except Exception:
                continue
            items.append(
                {
                    "name": path.name,
                    "steps": meta.get("steps", 0),
                    "loss": round(float(meta.get("loss_ema", 0.0)), 4),
                    "dataset": meta.get("dataset", "?"),
                    "label": meta.get("label", ""),
                    "created": meta.get("created", ""),
                    "size_mb": round(path.stat().st_size / 1e6, 2),
                }
            )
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
            busy = self.auto or self.pending > 0 or self.training_now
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
