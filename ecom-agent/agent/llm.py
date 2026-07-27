"""Optional LLM backend.

Provider `none` is the default and needs no network and no API key. It uses
templates, which are worse prose but cost nothing and never hallucinate a
product feature that does not exist.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request


class LLMError(RuntimeError):
    pass


def available(cfg) -> bool:
    provider = (cfg.llm.get("provider") or "none").lower()
    if provider == "none":
        return False
    if provider == "ollama":
        return bool(cfg.llm.get("base_url"))
    return bool(cfg.api_key())


def complete(cfg, prompt: str, *, system: str = "", max_tokens: int = 700) -> str:
    """Return model text, or raise LLMError. Callers should fall back."""
    provider = (cfg.llm.get("provider") or "none").lower()
    if provider == "none":
        raise LLMError("llm.provider is 'none'")

    model = cfg.llm.get("model") or ""
    key = cfg.api_key()

    if provider == "openai":
        if not key:
            raise LLMError(f"no API key in ${cfg.llm.get('api_key_env')}")
        return _post_json(
            "https://api.openai.com/v1/chat/completions",
            {
                "model": model or "gpt-4o-mini",
                "messages": (
                    ([{"role": "system", "content": system}] if system else [])
                    + [{"role": "user", "content": prompt}]
                ),
                "max_tokens": max_tokens,
            },
            {"Authorization": f"Bearer {key}"},
            lambda d: d["choices"][0]["message"]["content"],
        )

    if provider == "anthropic":
        if not key:
            raise LLMError(f"no API key in ${cfg.llm.get('api_key_env')}")
        return _post_json(
            "https://api.anthropic.com/v1/messages",
            {
                "model": model or "claude-3-5-haiku-latest",
                "max_tokens": max_tokens,
                "system": system or "",
                "messages": [{"role": "user", "content": prompt}],
            },
            {"x-api-key": key, "anthropic-version": "2023-06-01"},
            lambda d: d["content"][0]["text"],
        )

    if provider == "ollama":
        base = (cfg.llm.get("base_url") or "http://127.0.0.1:11434").rstrip("/")
        return _post_json(
            f"{base}/api/generate",
            {
                "model": model or "llama3.2",
                "prompt": (system + "\n\n" + prompt) if system else prompt,
                "stream": False,
            },
            {},
            lambda d: d.get("response", ""),
        )

    raise LLMError(f"unknown provider: {provider}")


def _post_json(url, body, headers, extract):
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    for k, v in headers.items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise LLMError(f"HTTP {exc.code}: {exc.read()[:200]!r}") from exc
    except Exception as exc:  # noqa: BLE001
        raise LLMError(str(exc)) from exc
    try:
        return extract(payload).strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError(f"unexpected response shape: {payload}") from exc
