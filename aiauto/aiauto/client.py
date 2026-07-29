"""The failover brain.

Free tiers run out. That is the whole problem with building on them, and it is
what this module solves: ask for a tier of quality, get an answer from whoever
still has quota. Rate-limited providers are remembered and skipped until their
cooldown expires, so a burned quota costs one failed call, not one per run.
"""
from __future__ import annotations

import os
import time

from . import providers as P
from .util import (Fail, HOME, append_log, dim, read_json, warn, write_json)

COOLDOWN_PATH = HOME / "cooldown.json"
USAGE_PATH = HOME / "usage.json"

# How long to skip a provider after it rate-limits us.
COOLDOWN_SECS = 900


def _cooldowns() -> dict:
    return read_json(COOLDOWN_PATH, {}) or {}


def _set_cooldown(name: str, secs: int = COOLDOWN_SECS) -> None:
    cd = _cooldowns()
    cd[name] = time.time() + secs
    write_json(COOLDOWN_PATH, cd)


def _cooling(name: str) -> float:
    """Seconds remaining, 0 if the provider is available."""
    until = (_cooldowns() or {}).get(name, 0)
    return max(0.0, float(until) - time.time())


def clear_cooldowns() -> None:
    write_json(COOLDOWN_PATH, {})


def record_usage(name: str, model: str, chars: int) -> None:
    day = time.strftime("%Y-%m-%d")
    u = read_json(USAGE_PATH, {}) or {}
    d = u.setdefault(day, {})
    row = d.setdefault(name, {"calls": 0, "chars": 0, "models": {}})
    row["calls"] += 1
    row["chars"] += chars
    row["models"][model] = row["models"].get(model, 0) + 1
    # keep a fortnight, no more
    for k in sorted(u)[:-14]:
        u.pop(k, None)
    write_json(USAGE_PATH, u)


def provider_key(name: str, cfg: dict) -> str:
    """Key from config, else the provider's env var. Env wins if config is blank."""
    pcfg = (cfg.get("providers") or {}).get(name) or {}
    key = pcfg.get("api_key") or ""
    if not key:
        env = P.spec(name).get("env")
        if env:
            key = os.environ.get(env, "")
    return key


def provider_cfg(name: str, cfg: dict) -> dict:
    pcfg = dict((cfg.get("providers") or {}).get(name) or {})
    pcfg["api_key"] = provider_key(name, cfg)
    return pcfg


def configured(name: str, cfg: dict) -> bool:
    """Can we actually call this provider right now?"""
    p = P.spec(name)
    if p["kind"] == "offline":
        return True
    if p.get("local"):
        return True          # reachability is discovered by trying
    if p.get("needs"):
        pc = (cfg.get("providers") or {}).get(name) or {}
        if not all(pc.get(n) for n in p["needs"]):
            return False
    return bool(provider_key(name, cfg))


def chain_for(cfg: dict, tier: str, only: str | None = None) -> list[str]:
    """Which providers to try, in order."""
    if only:
        if only not in P.PROVIDERS:
            raise Fail(f"Unknown provider '{only}'. See: ai providers")
        return [only]
    chain = list(cfg.get("chain") or []) or list(P.DEFAULT_CHAIN)
    ready = [n for n in chain if n in P.PROVIDERS and configured(n, cfg)]
    # Always keep a terminal fallback so a task never dies with nothing.
    if "offline" not in ready:
        ready.append("offline")
    return ready


class Result:
    def __init__(self, text: str, provider: str, model: str, secs: float,
                 tried: list[str]):
        self.text = text
        self.provider = provider
        self.model = model
        self.secs = secs
        self.tried = tried

    def __str__(self) -> str:
        return self.text


def complete(cfg: dict, prompt: str, *, system: str = "", tier: str | None = None,
             provider: str | None = None, temperature: float | None = None,
             max_tokens: int | None = None, json_mode: bool = False,
             history: list[dict] | None = None, quiet: bool = False,
             offline_fn=None) -> Result:
    """Try each free provider until one answers.

    offline_fn: optional callable(prompt, system) -> str used when every
    network provider is exhausted, so tasks can still emit a useful draft.
    """
    gen = cfg.get("generation") or {}
    tier = tier or cfg.get("default_tier") or "fast"
    if tier not in P.TIERS:
        raise Fail(f"Unknown tier '{tier}'. Use one of: {', '.join(P.TIERS)}")
    temperature = gen.get("temperature", 0.7) if temperature is None else temperature
    max_tokens = gen.get("max_tokens", 1200) if max_tokens is None else max_tokens
    timeout = int(gen.get("timeout", 120))

    messages: list[dict] = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.extend(history or [])
    messages.append({"role": "user", "content": prompt})

    order = chain_for(cfg, tier, provider)
    tried: list[str] = []
    errors: list[str] = []
    t0 = time.time()

    for name in order:
        p = P.spec(name)

        if p["kind"] == "offline":
            if offline_fn is None:
                errors.append("offline: no template for this task")
                continue
            text = offline_fn(prompt, system)
            if not quiet:
                warn("Every online provider was unavailable — using an offline draft.")
            return Result(text, "offline", "template", time.time() - t0, tried)

        # skip providers we know are rate-limited, unless explicitly requested
        left = _cooling(name)
        if left and not provider:
            errors.append(f"{name}: cooling down {int(left)}s")
            continue

        tried.append(name)
        pcfg = provider_cfg(name, cfg)
        try:
            if not quiet and len(tried) > 1:
                dim(f"trying {name}...")
            text, model = P.call(
                name, pcfg, messages, tier=tier, temperature=temperature,
                max_tokens=max_tokens, timeout=timeout, json_mode=json_mode,
            )
            record_usage(name, model, len(text))
            append_log("calls.log", f"{name}/{model} tier={tier} chars={len(text)}")
            return Result(text, name, model, time.time() - t0, tried)

        except P.RateLimited as e:
            _set_cooldown(name)
            errors.append(f"{name}: rate limited (skipping 15m)")
            append_log("calls.log", f"{name} RATE-LIMITED {e}")
            if not quiet:
                warn(f"{name} hit its free limit — moving to the next provider.")
        except P.ProviderError as e:
            errors.append(f"{name}: {e}")
            append_log("calls.log", f"{name} ERROR {e}")
        except Exception as e:  # never let one provider kill the run
            errors.append(f"{name}: {type(e).__name__}: {e}")
            append_log("calls.log", f"{name} CRASH {type(e).__name__}: {e}")

    detail = "\n  ".join(errors[-8:]) or "no providers configured"
    raise Fail(
        "Every provider failed.\n  " + detail +
        "\n\nAdd a free key with:  ai keys add groq     (see: ai keys)"
    )


def complete_json(cfg: dict, prompt: str, **kw):
    """Same as complete() but insists on parseable JSON."""
    from .parsing import parse_json
    kw.setdefault("json_mode", True)
    r = complete(cfg, prompt, **kw)
    return parse_json(r.text), r
