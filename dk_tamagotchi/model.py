"""백지에서 시작하는 초소형 GPT (PyTorch CPU 전용).

사전학습 가중치를 전혀 쓰지 않는다. 랜덤 초기화 상태에서 정말로 '갓 태어난'
상태이고, 밥(학습 스텝)을 줄수록 조금씩 말을 배운다.

기본 크기: n_layer=4, n_head=4, n_embd=96, block_size=128 → 약 47만 파라미터.
i5-8250U 같은 GPU 없는 미니PC에서도 CPU 만으로 돌아간다.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import torch
import torch.nn as nn
import torch.nn.functional as F

DEFAULT_CONFIG = {
    "n_layer": 4,
    "n_head": 4,
    "n_embd": 96,
    "block_size": 128,
    "mlp_ratio": 4,
    "dropout": 0.0,
}


@dataclass
class ModelConfig:
    vocab_size: int
    n_layer: int = 4
    n_head: int = 4
    n_embd: int = 96
    block_size: int = 128
    mlp_ratio: int = 4
    dropout: float = 0.0

    def to_dict(self) -> dict:
        return {
            "vocab_size": self.vocab_size,
            "n_layer": self.n_layer,
            "n_head": self.n_head,
            "n_embd": self.n_embd,
            "block_size": self.block_size,
            "mlp_ratio": self.mlp_ratio,
            "dropout": self.dropout,
        }


class CausalSelfAttention(nn.Module):
    def __init__(self, cfg: ModelConfig) -> None:
        super().__init__()
        assert cfg.n_embd % cfg.n_head == 0
        self.n_head = cfg.n_head
        self.head_dim = cfg.n_embd // cfg.n_head
        self.dropout = cfg.dropout
        self.qkv = nn.Linear(cfg.n_embd, 3 * cfg.n_embd, bias=True)
        self.proj = nn.Linear(cfg.n_embd, cfg.n_embd, bias=True)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        b, t, c = x.shape
        q, k, v = self.qkv(x).split(c, dim=2)
        q = q.view(b, t, self.n_head, self.head_dim).transpose(1, 2)
        k = k.view(b, t, self.n_head, self.head_dim).transpose(1, 2)
        v = v.view(b, t, self.n_head, self.head_dim).transpose(1, 2)
        y = F.scaled_dot_product_attention(
            q,
            k,
            v,
            attn_mask=None,
            dropout_p=self.dropout if self.training else 0.0,
            is_causal=True,
        )
        y = y.transpose(1, 2).contiguous().view(b, t, c)
        return self.proj(y)


class MLP(nn.Module):
    def __init__(self, cfg: ModelConfig) -> None:
        super().__init__()
        hidden = cfg.n_embd * cfg.mlp_ratio
        self.fc = nn.Linear(cfg.n_embd, hidden)
        self.proj = nn.Linear(hidden, cfg.n_embd)
        self.dropout = nn.Dropout(cfg.dropout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.dropout(self.proj(F.gelu(self.fc(x))))


class Block(nn.Module):
    def __init__(self, cfg: ModelConfig) -> None:
        super().__init__()
        self.ln1 = nn.LayerNorm(cfg.n_embd)
        self.attn = CausalSelfAttention(cfg)
        self.ln2 = nn.LayerNorm(cfg.n_embd)
        self.mlp = MLP(cfg)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = x + self.attn(self.ln1(x))
        x = x + self.mlp(self.ln2(x))
        return x


class MiniGPT(nn.Module):
    """decoder-only 트랜스포머. 작지만 구조는 진짜 GPT 와 같다."""

    def __init__(self, cfg: ModelConfig) -> None:
        super().__init__()
        self.cfg = cfg
        self.tok_emb = nn.Embedding(cfg.vocab_size, cfg.n_embd)
        self.pos_emb = nn.Embedding(cfg.block_size, cfg.n_embd)
        self.drop = nn.Dropout(cfg.dropout)
        self.blocks = nn.ModuleList([Block(cfg) for _ in range(cfg.n_layer)])
        self.ln_f = nn.LayerNorm(cfg.n_embd)
        self.head = nn.Linear(cfg.n_embd, cfg.vocab_size, bias=False)
        self.head.weight = self.tok_emb.weight  # 가중치 공유 (파라미터 절약)
        self.apply(self._init_weights)
        # GPT-2 방식 스케일링 (깊은 residual 누적을 안정화)
        for name, param in self.named_parameters():
            if name.endswith("proj.weight") or name.endswith("fc.weight"):
                nn.init.normal_(param, mean=0.0, std=0.02 / math.sqrt(2 * cfg.n_layer))

    @staticmethod
    def _init_weights(module: nn.Module) -> None:
        if isinstance(module, nn.Linear):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
            if module.bias is not None:
                nn.init.zeros_(module.bias)
        elif isinstance(module, nn.Embedding):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def num_params(self) -> int:
        # 가중치 공유로 중복 계산되는 head 는 빼고 센다.
        return sum(p.numel() for p in self.parameters()) - self.head.weight.numel()

    def forward(
        self, idx: torch.Tensor, targets: torch.Tensor | None = None
    ) -> tuple[torch.Tensor, torch.Tensor | None]:
        b, t = idx.shape
        if t > self.cfg.block_size:
            raise ValueError(f"block_size({self.cfg.block_size})보다 긴 입력입니다: {t}")
        pos = torch.arange(t, device=idx.device)
        x = self.tok_emb(idx) + self.pos_emb(pos)[None, :, :]
        x = self.drop(x)
        for block in self.blocks:
            x = block(x)
        x = self.ln_f(x)
        logits = self.head(x)
        loss = None
        if targets is not None:
            loss = F.cross_entropy(
                logits.view(-1, logits.size(-1)), targets.reshape(-1), ignore_index=-1
            )
        return logits, loss

    @torch.no_grad()
    def generate(
        self,
        idx: torch.Tensor,
        max_new_tokens: int = 32,
        temperature: float = 0.85,
        top_k: int = 40,
        repetition_penalty: float = 1.05,
        stop_ids: tuple[int, ...] = (),
        ban_ids: tuple[int, ...] = (),
    ) -> torch.Tensor:
        """이어쓰기 생성. temperature<=0 이면 greedy(인터뷰 스냅샷용).

        ban_ids 는 절대 만들지 않을 토큰 (PAD/UNK/BOS 를 막으면 항상 자모가 나온다).
        """
        for _ in range(max_new_tokens):
            idx_cond = idx[:, -self.cfg.block_size :]
            logits, _ = self(idx_cond)
            logits = logits[:, -1, :].float()
            for batch_i in range(idx.shape[0]):
                for token_id in set(idx[batch_i].tolist()):
                    if logits[batch_i, token_id] > 0:
                        logits[batch_i, token_id] /= repetition_penalty
                    else:
                        logits[batch_i, token_id] *= repetition_penalty
            if ban_ids:
                logits[:, list(ban_ids)] = float("-inf")
            if temperature <= 0:
                next_id = torch.argmax(logits, dim=-1, keepdim=True)
            else:
                logits = logits / temperature
                if top_k and top_k < logits.size(-1):
                    kth = torch.topk(logits, top_k, dim=-1).values[:, -1:]
                    logits = logits.masked_fill(logits < kth, float("-inf"))
                probs = F.softmax(logits, dim=-1)
                next_id = torch.multinomial(probs, num_samples=1)
            idx = torch.cat([idx, next_id], dim=1)
            if stop_ids and int(next_id[0, 0]) in stop_ids:
                break
        return idx


def build_model(vocab_size: int, **overrides) -> MiniGPT:
    cfg = ModelConfig(vocab_size=vocab_size, **{**DEFAULT_CONFIG, **overrides})
    return MiniGPT(cfg)
