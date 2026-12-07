"""모델 구조 단위 테스트."""

import math

import pytest
import torch

from dk_tamagotchi.model import MiniGPT, ModelConfig, build_model
from dk_tamagotchi.tokenizer import BOS_ID, PAD_ID, UNK_ID, JamoTokenizer


@pytest.fixture(scope="module")
def tok():
    return JamoTokenizer()


@pytest.fixture(scope="module")
def model(tok):
    torch.manual_seed(0)
    return build_model(tok.vocab_size)


def test_default_config_matches_brief(tok):
    m = build_model(tok.vocab_size)
    assert m.cfg.n_layer == 4
    assert m.cfg.n_head == 4
    assert m.cfg.n_embd == 96
    assert m.cfg.block_size == 128


def test_parameter_count_in_range(model):
    n = model.num_params()
    assert 100_000 <= n <= 500_000, n


def test_forward_shapes_and_initial_loss(model, tok):
    x = torch.randint(3, tok.vocab_size, (2, 16))
    y = torch.randint(3, tok.vocab_size, (2, 16))
    logits, loss = model(x, y)
    assert tuple(logits.shape) == (2, 16, tok.vocab_size)
    # 랜덤 초기화 손실은 ln(어휘수) 근처
    assert abs(float(loss.detach()) - math.log(tok.vocab_size)) < 0.6


def test_block_size_guard(model):
    x = torch.zeros(1, model.cfg.block_size + 1, dtype=torch.long)
    with pytest.raises(ValueError):
        model(x)


def test_generate_length_and_banned_tokens(model, tok):
    torch.manual_seed(1)
    x = torch.tensor([[BOS_ID] + tok.encode("안녕?")])
    out = model.generate(
        x,
        max_new_tokens=10,
        temperature=0.9,
        top_k=40,
        ban_ids=(PAD_ID, BOS_ID, UNK_ID),
    )
    assert out.shape == (1, x.shape[1] + 10)
    new = out[0, x.shape[1] :].tolist()
    assert all(0 <= i < tok.vocab_size for i in new)
    assert PAD_ID not in new and BOS_ID not in new and UNK_ID not in new


def test_generate_greedy_is_deterministic(model, tok):
    x = torch.tensor([[BOS_ID] + tok.encode("바다")])
    a = model.generate(x, max_new_tokens=6, temperature=0.0, top_k=0)
    b = model.generate(x, max_new_tokens=6, temperature=0.0, top_k=0)
    assert torch.equal(a, b)


def test_weight_tying(model):
    assert model.head.weight is model.tok_emb.weight


def test_state_dict_roundtrip(tok, tmp_path):
    torch.manual_seed(3)
    m1 = build_model(tok.vocab_size)
    path = tmp_path / "m.pt"
    torch.save(m1.state_dict(), path)
    m2 = MiniGPT(ModelConfig(vocab_size=tok.vocab_size))
    m2.load_state_dict(torch.load(path, weights_only=True))
    x = torch.randint(3, tok.vocab_size, (1, 8))
    with torch.no_grad():
        a, _ = m1(x)
        b, _ = m2(x)
    assert torch.allclose(a, b, atol=1e-6)
