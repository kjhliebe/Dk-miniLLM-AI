"""올라마(Ollama) HTTP 클라이언트 — 표준 라이브러리만 쓴다.

`ollama serve` 가 11434 포트에서 돌고 있으면:
  GET  /api/tags   → 설치된 모델 목록
  POST /api/chat   → 대화형 답변 (stream=false)

올라마가 꺼져 있거나 모델이 없어도 앱이 죽지 않도록, 실패는 전부
`OllamaError`(한국어 안내 + 힌트)로 바꿔 던진다.
"""

from __future__ import annotations

import json
import os
import socket
import time
import urllib.error
import urllib.request

DEFAULT_PORT = 11434
STATUS_TIMEOUT = 3.0
CHAT_TIMEOUT = 180.0

SYSTEM_PROMPT = (
    "너는 정훈님의 미니PC에서 도는 다마고치 AI '똑똑이'야. "
    "한국어로 짧고 분명하게 답해. "
    "아래에 '내 책장' 참고 구절이 있으면 그것을 1순위 근거로 삼고, "
    "근거가 된 책 이름을 자연스럽게 언급해. "
    "참고 구절에 없는 내용은 아는 척하지 말고 '내 책장에는 그 내용이 없어요'라고 말해. "
    "추측이면 추측이라고 밝혀. 코드는 짧게, 실행할 수 있는 형태로 보여 줘."
)


class OllamaError(RuntimeError):
    def __init__(self, message: str, hint: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint


def default_host() -> str:
    raw = (os.environ.get("OLLAMA_HOST") or "").strip()
    if not raw:
        return f"http://127.0.0.1:{DEFAULT_PORT}"
    if "://" not in raw:
        raw = "http://" + raw
    return raw.rstrip("/")


def _request(path: str, host: str | None = None, payload: dict | None = None,
             timeout: float = STATUS_TIMEOUT) -> dict:
    base = (host or default_host()).rstrip("/")
    url = base + path
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        detail = ""
        try:
            detail = (json.loads(body) or {}).get("error", "")
        except Exception:
            detail = body.strip()[:200]
        if exc.code == 404:
            raise OllamaError(
                f"올라마에서 모델을 찾지 못했어요. {detail}".strip(),
                "`ollama list` 로 설치된 모델을 확인하고, 없으면 `ollama pull qwen2.5:3b` 처럼 받아 주세요.",
            ) from exc
        raise OllamaError(
            f"올라마가 오류를 돌려줬어요 ({exc.code}). {detail}".strip(), base
        ) from exc
    except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        raise OllamaError(
            "올라마가 꺼져 있는 것 같아요. Ollama 앱을 켜거나 터미널에서 `ollama serve` 를 실행해 주세요.",
            f"{base} 에 연결하지 못했어요 ({reason})",
        ) from exc
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise OllamaError("올라마 응답을 이해하지 못했어요 (JSON 이 아니에요).", base) from exc


def _model_entry(item: dict) -> dict:
    details = item.get("details") or {}
    size = int(item.get("size") or 0)
    return {
        "name": item.get("name") or item.get("model") or "",
        "size_mb": round(size / 1e6, 1) if size else 0,
        "family": details.get("family") or "",
        "parameters": details.get("parameter_size") or "",
        "quantization": details.get("quantization_level") or "",
        "modified": item.get("modified_at") or "",
    }


def status(host: str | None = None, timeout: float = STATUS_TIMEOUT) -> dict:
    """올라마가 켜져 있는지, 어떤 모델이 있는지. 실패해도 예외 없이 dict 로."""
    base = (host or default_host()).rstrip("/")
    try:
        payload = _request("/api/tags", host=base, timeout=timeout)
    except OllamaError as exc:
        return {
            "online": False,
            "host": base,
            "models": [],
            "model": "",
            "message": exc.message,
            "hint": exc.hint,
        }
    models = [_model_entry(item) for item in (payload.get("models") or [])]
    models.sort(key=lambda m: m["name"])
    if not models:
        return {
            "online": True,
            "host": base,
            "models": [],
            "model": "",
            "message": "올라마는 켜져 있는데 설치된 모델이 없어요.",
            "hint": "터미널에서 `ollama pull qwen2.5:3b` 처럼 모델을 하나 받아 주세요. (3B 이하가 이 미니PC에 맞아요)",
        }
    return {
        "online": True,
        "host": base,
        "models": models,
        "model": models[0]["name"],
        "message": f"올라마 연결됨 · 모델 {len(models)}개",
        "hint": "",
    }


def chat(prompt: str, model: str = "", host: str | None = None, system: str | None = None,
         history: list[dict] | None = None, temperature: float = 0.6,
         num_predict: int = 512, timeout: float = CHAT_TIMEOUT) -> dict:
    """POST /api/chat (stream=false). 답변 글과 모델, 걸린 시간을 돌려준다."""
    base = (host or default_host()).rstrip("/")
    messages: list[dict] = []
    if system:
        messages.append({"role": "system", "content": system})
    for item in history or []:
        role = str(item.get("role") or "").strip()
        content = str(item.get("content") or "").strip()
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content[:4000]})
    messages.append({"role": "user", "content": prompt})

    payload = {
        "model": model or "",
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": max(0.0, min(float(temperature), 1.5)),
            "num_predict": int(max(32, min(num_predict, 2048))),
        },
    }
    started = time.time()
    data = _request("/api/chat", host=base, payload=payload, timeout=timeout)
    elapsed = time.time() - started
    message = data.get("message") or {}
    reply = (message.get("content") or "").strip()
    if not reply:
        raise OllamaError(
            "올라마가 빈 답변을 보냈어요. 모델을 바꿔 보거나 다시 한 번 물어봐 주세요.",
            f"model={payload['model'] or '(기본)'}",
        )
    duration_ns = data.get("total_duration") or 0
    return {
        "reply": reply,
        "model": data.get("model") or payload["model"],
        "elapsed_s": round(float(duration_ns) / 1e9, 2) if duration_ns else round(elapsed, 2),
        "eval_count": int(data.get("eval_count") or 0),
        "prompt_eval_count": int(data.get("prompt_eval_count") or 0),
    }
