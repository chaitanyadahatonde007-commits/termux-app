"""LLM access with an OpenAI-compatible client plus a fully offline fallback.

Supported providers (config.llm.provider):
  groq | openai | openrouter | together | ollama | offline
Anything OpenAI-compatible works by setting base_url + model.
"""
from __future__ import annotations

import json
import random
import re
import urllib.error
import urllib.request

from .util import Fail, warn

PRESETS = {
    "groq": ("https://api.groq.com/openai/v1", "llama-3.3-70b-versatile"),
    "openai": ("https://api.openai.com/v1", "gpt-4o-mini"),
    "openrouter": ("https://openrouter.ai/api/v1", "meta-llama/llama-3.3-70b-instruct"),
    "together": ("https://api.together.xyz/v1", "meta-llama/Llama-3.3-70B-Instruct-Turbo"),
    "ollama": ("http://127.0.0.1:11434/v1", "llama3.1"),
}


class LLM:
    def __init__(self, cfg: dict):
        c = cfg.get("llm", {})
        self.provider = (c.get("provider") or "offline").lower()
        base, model = PRESETS.get(self.provider, ("", ""))
        self.base_url = (c.get("base_url") or base).rstrip("/")
        self.model = c.get("model") or model
        self.api_key = c.get("api_key") or ""
        self.offline = self.provider == "offline" or not self.base_url
        if not self.offline and not self.api_key and self.provider != "ollama":
            warn(f"No API key for '{self.provider}' — falling back to offline templates.")
            self.offline = True

    # ---------------------------------------------------------------- core
    def chat(self, system: str, user: str, max_tokens: int = 900, temperature: float = 0.85) -> str:
        if self.offline:
            raise Fail("LLM is offline")
        body = json.dumps(
            {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
        ).encode()
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key or 'ollama'}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:300]
            raise Fail(f"LLM HTTP {e.code}: {detail}") from e
        except Exception as e:
            raise Fail(f"LLM request failed: {e}") from e
        return data["choices"][0]["message"]["content"].strip()

    def json_chat(self, system: str, user: str, **kw):
        raw = self.chat(system + "\nReply with JSON only. No markdown fences.", user, **kw)
        return parse_json(raw)


def parse_json(raw: str):
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.MULTILINE).strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    m = re.search(r"[\[{].*[\]}]", raw, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError as e:
            raise Fail(f"LLM returned unparseable JSON: {e}")
    raise Fail("LLM returned no JSON")


# ------------------------------------------------------------------ offline
_OFFLINE_ANGLES = [
    "the part almost nobody gets right about {t}",
    "what actually happens behind the scenes with {t}",
    "{t}, explained in under a minute",
    "the mistake most people make with {t}",
    "3 things that changed how I think about {t}",
    "why {t} works better than you'd expect",
    "the hidden cost of {t}",
    "{t}: what the numbers really say",
]


def offline_topics(niche: str, n: int, seed: int | None = None) -> list[str]:
    rnd = random.Random(seed)
    angles = _OFFLINE_ANGLES[:]
    rnd.shuffle(angles)
    out = []
    for i in range(n):
        out.append(angles[i % len(angles)].format(t=niche).capitalize())
    return out


def offline_script(topic: str, target_words: int, seed: int | None = None) -> str:
    """A structured hook→body→payoff→CTA skeleton. Deliberately generic:
    it exists so the pipeline runs end to end without any API key."""
    rnd = random.Random(seed)
    hook = rnd.choice(
        [
            f"Here's something about {topic} that sounds wrong until you check it.",
            f"Most explanations of {topic} skip the one detail that matters.",
            f"You've probably heard of {topic}. You probably haven't heard this part.",
        ]
    )
    beats = [
        f"Start with the basics. {topic.capitalize()} is easy to describe and surprisingly hard to get right.",
        "The first thing to notice is that the obvious answer is usually the incomplete one.",
        "Look at what actually changes when the conditions change, and a pattern shows up fast.",
        "That pattern is the whole story, and once you see it you cannot unsee it.",
        "It also explains why the common advice keeps failing for so many people.",
        "The practical takeaway is simpler than the theory behind it.",
    ]
    rnd.shuffle(beats)
    body = " ".join(beats)
    payoff = "So the next time this comes up, you'll know exactly what to look for."
    cta = "Follow for more like this."
    text = f"{hook} {body} {payoff} {cta}"
    words = text.split()
    if len(words) > target_words:
        cut = " ".join(words[: max(20, target_words - 8)])
        cut = cut.rstrip(",.;:") + "."
        text = f"{cut} {payoff} {cta}"
    return text


def offline_seo(topic: str, script: str) -> dict:
    t = topic.strip().rstrip(".")
    title = t if len(t) <= 92 else t[:89] + "..."
    words = [w.lower() for w in re.findall(r"[A-Za-z]{4,}", topic)]
    tags = list(dict.fromkeys(words + ["shorts", "explained", "facts", "learn"]))[:15]
    desc = (
        f"{title}\n\n"
        f"{script[:280].strip()}...\n\n"
        f"#shorts #{(words[0] if words else 'learn')}"
    )
    return {"title": title, "description": desc, "tags": tags}
