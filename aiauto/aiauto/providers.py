"""Registry of FREE AI providers + the HTTP calls to reach them.

Every provider listed here has a genuinely free tier. `cc` records whether a
credit card is needed to sign up, so `ai keys` can recommend the no-card ones
first.

Two wire formats cover everything:
  kind="openai"  -> POST {base}/chat/completions   (the de-facto standard)
  kind="gemini"  -> POST {base}/models/{m}:generateContent

Model IDs drift as free tiers change, so nothing here is load-bearing:
`ai models --refresh` queries each provider's live /models list and caches it.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

from .util import Fail, read_json, write_json, HOME

USER_AGENT = "aiauto/1.0 (+termux)"
MODELS_CACHE = HOME / "models-cache.json"


class RateLimited(Exception):
    """Provider said 429 / out of quota. Try the next one in the chain."""


class ProviderError(Exception):
    """Provider failed for some other reason. Try the next one."""


# --------------------------------------------------------------------------
# tier meanings:
#   fast  cheap + quick, the default workhorse
#   deep  best reasoning the free tier offers
#   code  best at code / structured output
#   long  biggest context window
# --------------------------------------------------------------------------
PROVIDERS: dict[str, dict] = {
    "groq": {
        "label": "Groq",
        "kind": "openai",
        "base_url": "https://api.groq.com/openai/v1",
        "env": "GROQ_API_KEY",
        "signup": "https://console.groq.com/keys",
        "cc": False,
        "free": "1k req/day, 30 req/min — fastest free inference there is",
        "models": {
            "fast": "openai/gpt-oss-20b",
            "deep": "openai/gpt-oss-120b",
            "code": "openai/gpt-oss-120b",
            "long": "openai/gpt-oss-120b",
        },
        "note": "llama-3.3-70b-versatile / llama-3.1-8b-instant shut down 2026-08-16.",
    },
    "gemini": {
        "label": "Google AI Studio (Gemini)",
        "kind": "gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "env": "GEMINI_API_KEY",
        "signup": "https://aistudio.google.com/apikey",
        "cc": False,
        "free": "up to 1,500 req/day on Flash — the most generous free tier",
        "models": {
            "fast": "gemini-2.5-flash",
            "deep": "gemini-2.5-pro",
            "code": "gemini-2.5-pro",
            "long": "gemini-2.5-flash",
        },
    },
    "openrouter": {
        "label": "OpenRouter",
        "kind": "openai",
        "base_url": "https://openrouter.ai/api/v1",
        "env": "OPENROUTER_API_KEY",
        "signup": "https://openrouter.ai/keys",
        "cc": False,
        "free": "50 req/day across every model whose ID ends in :free",
        "free_filter": ":free",
        "models": {
            "fast": "meta-llama/llama-3.3-70b-instruct:free",
            "deep": "deepseek/deepseek-r1:free",
            "code": "qwen/qwen-2.5-coder-32b-instruct:free",
            "long": "google/gemini-2.0-flash-exp:free",
        },
        "headers": {
            "HTTP-Referer": "https://github.com/termux/termux-app",
            "X-Title": "aiauto",
        },
    },
    "cerebras": {
        "label": "Cerebras",
        "kind": "openai",
        "base_url": "https://api.cerebras.ai/v1",
        "env": "CEREBRAS_API_KEY",
        "signup": "https://cloud.cerebras.ai/",
        "cc": False,
        "free": "~1M tokens/day, very fast",
        "models": {
            "fast": "llama3.1-8b",
            "deep": "gpt-oss-120b",
            "code": "gpt-oss-120b",
            "long": "llama-3.3-70b",
        },
    },
    "mistral": {
        "label": "Mistral AI",
        "kind": "openai",
        "base_url": "https://api.mistral.ai/v1",
        "env": "MISTRAL_API_KEY",
        "signup": "https://console.mistral.ai/api-keys",
        "cc": False,
        "free": "large monthly allowance on the Experiment tier",
        "models": {
            "fast": "mistral-small-latest",
            "deep": "mistral-large-latest",
            "code": "codestral-latest",
            "long": "mistral-large-latest",
        },
    },
    "github": {
        "label": "GitHub Models",
        "kind": "openai",
        "base_url": "https://models.github.ai/inference",
        "env": "GITHUB_TOKEN",
        "signup": "https://github.com/settings/tokens  (fine-grained, models:read)",
        "cc": False,
        "free": "free with any GitHub account — frontier models, low daily cap",
        "models": {
            "fast": "openai/gpt-4.1-mini",
            "deep": "openai/gpt-4.1",
            "code": "openai/gpt-4.1",
            "long": "openai/gpt-4.1",
        },
    },
    "nvidia": {
        "label": "NVIDIA NIM",
        "kind": "openai",
        "base_url": "https://integrate.api.nvidia.com/v1",
        "env": "NVIDIA_API_KEY",
        "signup": "https://build.nvidia.com/",
        "cc": False,
        "free": "1,000 free credits, 90+ models",
        "models": {
            "fast": "meta/llama-3.1-8b-instruct",
            "deep": "openai/gpt-oss-120b",
            "code": "qwen/qwen2.5-coder-32b-instruct",
            "long": "meta/llama-3.3-70b-instruct",
        },
    },
    "cohere": {
        "label": "Cohere",
        "kind": "openai",
        "base_url": "https://api.cohere.ai/compatibility/v1",
        "env": "COHERE_API_KEY",
        "signup": "https://dashboard.cohere.com/api-keys",
        "cc": False,
        "free": "~1k calls/month — trial keys are non-commercial, mind the terms",
        "commercial": False,
        "models": {
            "fast": "command-r7b-12-2024",
            "deep": "command-a-03-2025",
            "code": "command-a-03-2025",
            "long": "command-a-03-2025",
        },
    },
    "huggingface": {
        "label": "Hugging Face Router",
        "kind": "openai",
        "base_url": "https://router.huggingface.co/v1",
        "env": "HF_TOKEN",
        "signup": "https://huggingface.co/settings/tokens",
        "cc": False,
        "free": "small monthly credit across thousands of open models",
        "models": {
            "fast": "meta-llama/Llama-3.1-8B-Instruct",
            "deep": "meta-llama/Llama-3.3-70B-Instruct",
            "code": "Qwen/Qwen2.5-Coder-32B-Instruct",
            "long": "meta-llama/Llama-3.3-70B-Instruct",
        },
    },
    "sambanova": {
        "label": "SambaNova",
        "kind": "openai",
        "base_url": "https://api.sambanova.ai/v1",
        "env": "SAMBANOVA_API_KEY",
        "signup": "https://cloud.sambanova.ai/apis",
        "cc": False,
        "free": "free tier incl. very large Llama models",
        "models": {
            "fast": "Meta-Llama-3.1-8B-Instruct",
            "deep": "Meta-Llama-3.3-70B-Instruct",
            "code": "Qwen2.5-Coder-32B-Instruct",
            "long": "Meta-Llama-3.3-70B-Instruct",
        },
    },
    "cloudflare": {
        "label": "Cloudflare Workers AI",
        "kind": "openai",
        # {account_id} is substituted from providers.cloudflare.account_id
        "base_url": "https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1",
        "env": "CLOUDFLARE_API_TOKEN",
        "signup": "https://dash.cloudflare.com/profile/api-tokens",
        "cc": False,
        "free": "10k neurons/day",
        "needs": ["account_id"],
        "models": {
            "fast": "@cf/meta/llama-3.1-8b-instruct",
            "deep": "@cf/openai/gpt-oss-120b",
            "code": "@cf/qwen/qwen2.5-coder-32b-instruct",
            "long": "@cf/meta/llama-4-scout-17b-16e-instruct",
        },
    },
    # ---------------------------------------------------------------- local
    "ollama": {
        "label": "Ollama (on-device)",
        "kind": "openai",
        "base_url": "http://127.0.0.1:11434/v1",
        "env": "",
        "signup": "pkg install ollama && ollama serve",
        "cc": False,
        "local": True,
        "free": "unlimited, private, no network — needs a few GB of RAM",
        "models": {
            "fast": "llama3.2:3b",
            "deep": "llama3.1:8b",
            "code": "qwen2.5-coder:7b",
            "long": "llama3.1:8b",
        },
    },
    "llamacpp": {
        "label": "llama.cpp / LM Studio (on-device)",
        "kind": "openai",
        "base_url": "http://127.0.0.1:8080/v1",
        "env": "",
        "signup": "llama-server -m model.gguf --port 8080",
        "cc": False,
        "local": True,
        "free": "unlimited, private, no network",
        "models": {
            "fast": "local-model", "deep": "local-model",
            "code": "local-model", "long": "local-model",
        },
    },
    "offline": {
        "label": "Offline templates (no model)",
        "kind": "offline",
        "base_url": "",
        "env": "",
        "signup": "",
        "cc": False,
        "local": True,
        "free": "always works, zero setup — structured drafts, not real writing",
        "models": {"fast": "template", "deep": "template",
                   "code": "template", "long": "template"},
    },
}

# Order matters: this is the default failover chain. No-credit-card, highest
# free quota and fastest first; local and offline last so there is always a
# working answer at the end of the chain.
DEFAULT_CHAIN = [
    "groq", "gemini", "cerebras", "openrouter", "mistral",
    "github", "nvidia", "sambanova", "huggingface", "cloudflare",
    "ollama", "llamacpp", "offline",
]

TIERS = ("fast", "deep", "code", "long")


def spec(name: str) -> dict:
    p = PROVIDERS.get(name)
    if not p:
        raise Fail(f"Unknown provider '{name}'. Try: {', '.join(PROVIDERS)}")
    return p


def base_url(name: str, pcfg: dict) -> str:
    p = spec(name)
    url = (pcfg.get("base_url") or p["base_url"]).rstrip("/")
    if "{account_id}" in url:
        acct = pcfg.get("account_id", "")
        if not acct:
            raise ProviderError("cloudflare needs an account_id — run: ai keys set cloudflare")
        url = url.replace("{account_id}", acct)
    return url


def resolve_model(name: str, pcfg: dict, tier: str) -> str:
    """Explicit config wins, then the tier default, then the fast default."""
    if pcfg.get("model"):
        return str(pcfg["model"])
    by_tier = pcfg.get("models") or {}
    if by_tier.get(tier):
        return str(by_tier[tier])
    p = spec(name)
    return p["models"].get(tier) or p["models"]["fast"]


def _request(url: str, *, data: bytes | None, headers: dict, timeout: int,
             method: str = "POST") -> dict:
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:400]
        if e.code in (429, 402):
            raise RateLimited(f"HTTP {e.code} quota/rate limit: {body}") from e
        if e.code in (401, 403):
            raise ProviderError(f"HTTP {e.code} auth rejected — check the key: {body}") from e
        raise ProviderError(f"HTTP {e.code}: {body}") from e
    except urllib.error.URLError as e:
        raise ProviderError(f"network unreachable: {e.reason}") from e
    except json.JSONDecodeError as e:
        raise ProviderError(f"provider returned non-JSON: {e}") from e
    except TimeoutError as e:
        raise ProviderError("request timed out") from e


def call(name: str, pcfg: dict, messages: list[dict], *, tier: str = "fast",
         temperature: float = 0.7, max_tokens: int = 1200,
         timeout: int = 120, json_mode: bool = False) -> tuple[str, str]:
    """Send a chat and return (text, model_used). Raises RateLimited/ProviderError."""
    p = spec(name)
    kind = p["kind"]
    if kind == "offline":
        raise ProviderError("offline provider produces templates, not chat")

    key = pcfg.get("api_key", "")
    if p["env"] and not key and not p.get("local"):
        raise ProviderError(f"no API key set for {name}")

    model = resolve_model(name, pcfg, tier)
    url = base_url(name, pcfg)

    if kind == "gemini":
        return _call_gemini(url, key, model, messages, temperature,
                            max_tokens, timeout, json_mode)
    return _call_openai(p, url, key, model, messages, temperature,
                        max_tokens, timeout, json_mode)


def _call_openai(p: dict, url: str, key: str, model: str, messages: list[dict],
                 temperature: float, max_tokens: int, timeout: int,
                 json_mode: bool) -> tuple[str, str]:
    payload: dict = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    headers = {
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
        "Authorization": f"Bearer {key or 'local'}",
    }
    headers.update(p.get("headers") or {})

    data = _request(f"{url}/chat/completions", data=json.dumps(payload).encode(),
                    headers=headers, timeout=timeout)

    choices = data.get("choices") or []
    if not choices:
        # some gateways surface quota problems in the body with HTTP 200
        msg = json.dumps(data.get("error") or data)[:300]
        if "rate" in msg.lower() or "quota" in msg.lower() or "limit" in msg.lower():
            raise RateLimited(msg)
        raise ProviderError(f"no choices in response: {msg}")
    text = (choices[0].get("message") or {}).get("content") or ""
    if isinstance(text, list):  # a few providers return content parts
        text = "".join(part.get("text", "") for part in text if isinstance(part, dict))
    if not text.strip():
        raise ProviderError("provider returned an empty message")
    return text.strip(), model


def _call_gemini(url: str, key: str, model: str, messages: list[dict],
                 temperature: float, max_tokens: int, timeout: int,
                 json_mode: bool) -> tuple[str, str]:
    system = "\n".join(m["content"] for m in messages if m["role"] == "system")
    contents = []
    for m in messages:
        if m["role"] == "system":
            continue
        contents.append({
            "role": "model" if m["role"] == "assistant" else "user",
            "parts": [{"text": m["content"]}],
        })
    payload: dict = {
        "contents": contents,
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        },
    }
    if system:
        payload["systemInstruction"] = {"parts": [{"text": system}]}
    if json_mode:
        payload["generationConfig"]["responseMimeType"] = "application/json"

    data = _request(
        f"{url}/models/{urllib.parse.quote(model)}:generateContent",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT,
                 "x-goog-api-key": key},
        timeout=timeout,
    )
    cands = data.get("candidates") or []
    if not cands:
        fb = data.get("promptFeedback") or {}
        raise ProviderError(f"no candidates (blocked?): {json.dumps(fb)[:200]}")
    parts = (cands[0].get("content") or {}).get("parts") or []
    text = "".join(pt.get("text", "") for pt in parts).strip()
    if not text:
        reason = cands[0].get("finishReason", "unknown")
        raise ProviderError(f"empty response (finishReason={reason})")
    return text, model


def list_models(name: str, pcfg: dict, timeout: int = 30) -> list[str]:
    """Ask the provider what it actually serves right now."""
    p = spec(name)
    key = pcfg.get("api_key", "")
    url = base_url(name, pcfg)

    if p["kind"] == "gemini":
        data = _request(f"{url}/models", data=None, method="GET",
                        headers={"x-goog-api-key": key, "User-Agent": USER_AGENT},
                        timeout=timeout)
        out = []
        for m in data.get("models", []):
            if "generateContent" in (m.get("supportedGenerationMethods") or []):
                out.append(m["name"].removeprefix("models/"))
        return sorted(out)

    if p["kind"] == "offline":
        return ["template"]

    data = _request(f"{url}/models", data=None, method="GET",
                    headers={"Authorization": f"Bearer {key or 'local'}",
                             "User-Agent": USER_AGENT},
                    timeout=timeout)
    items = data.get("data") or data.get("models") or []
    out = []
    for m in items:
        mid = m.get("id") or m.get("name") if isinstance(m, dict) else str(m)
        if mid:
            out.append(str(mid))
    # OpenRouter serves paid models too; only the :free ones cost nothing
    filt = p.get("free_filter")
    if filt:
        free = [m for m in out if filt in m]
        if free:
            return sorted(free)
    return sorted(out)


def cache_models(name: str, models: list[str]) -> None:
    cache = read_json(MODELS_CACHE, {}) or {}
    cache[name] = models
    write_json(MODELS_CACHE, cache)


def cached_models(name: str) -> list[str]:
    return (read_json(MODELS_CACHE, {}) or {}).get(name, [])
