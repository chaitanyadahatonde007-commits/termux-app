"""Shared helpers: config loading, paths, logging, ffmpeg discovery."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"
ASSETS = ROOT / "assets"

C_RESET = "\033[0m"
C_DIM = "\033[2m"
C_OK = "\033[32m"
C_WARN = "\033[33m"
C_ERR = "\033[31m"
C_INFO = "\033[36m"


def _c(code: str, msg: str) -> str:
    if os.environ.get("NO_COLOR") or not sys.stdout.isatty():
        return msg
    return f"{code}{msg}{C_RESET}"


def log(msg: str) -> None:
    print(f"{_c(C_INFO, '›')} {msg}", flush=True)


def ok(msg: str) -> None:
    print(f"{_c(C_OK, '✓')} {msg}", flush=True)


def warn(msg: str) -> None:
    print(f"{_c(C_WARN, '!')} {msg}", flush=True)


def err(msg: str) -> None:
    print(f"{_c(C_ERR, '✗')} {msg}", file=sys.stderr, flush=True)


def dim(msg: str) -> None:
    print(_c(C_DIM, f"  {msg}"), flush=True)


class Fail(Exception):
    """Fatal, user-actionable error."""


DEFAULT_CONFIG = {
    "channel": {
        "niche": "surprising science facts",
        "language": "en",
        "format": "shorts",
        "target_words": 110,
    },
    "llm": {
        "provider": "offline",
        "api_key": "",
        "base_url": "",
        "model": "",
    },
    "tts": {
        "provider": "edge",
        "voice": "en-US-AriaNeural",
        "rate": "+8%",
        "pitch": "+0Hz",
    },
    "visuals": {
        "provider": "procedural",
        "pexels_api_key": "",
        "palette": "auto",
    },
    "render": {
        "fps": 30,
        "music": "",
        "music_volume": 0.10,
        "captions": True,
        "caption_font": "DejaVu Sans",
        "caption_size": 0,
    },
    "youtube": {
        "enabled": False,
        "privacy": "private",
        "category_id": "27",
        "made_for_kids": False,
        "client_secrets": "client_secret.json",
        "token_file": "token.json",
        "disclose_synthetic": True,
    },
    "schedule": {
        "videos_per_day": 1,
        "hours": ["09:00"],
    },
}


def _deep_merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(path: str | os.PathLike | None = None) -> dict:
    p = Path(path) if path else ROOT / "config.json"
    user = {}
    if p.exists():
        try:
            user = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise Fail(f"config.json is not valid JSON: {e}") from e
    else:
        warn(f"{p.name} not found — using built-in defaults (offline mode).")
    cfg = _deep_merge(DEFAULT_CONFIG, user)

    # env overrides win, so you can keep keys out of the file
    env_map = {
        "YTA_LLM_API_KEY": ("llm", "api_key"),
        "YTA_LLM_PROVIDER": ("llm", "provider"),
        "YTA_LLM_MODEL": ("llm", "model"),
        "YTA_LLM_BASE_URL": ("llm", "base_url"),
        "YTA_PEXELS_KEY": ("visuals", "pexels_api_key"),
    }
    for env, (a, b) in env_map.items():
        val = os.environ.get(env)
        if val:
            cfg[a][b] = val
    cfg["_path"] = str(p)
    return cfg


def dimensions(cfg: dict) -> tuple[int, int]:
    fmt = str(cfg["channel"].get("format", "shorts")).lower()
    if fmt in ("long", "landscape", "16:9"):
        return 1920, 1080
    if fmt in ("square", "1:1"):
        return 1080, 1080
    return 1080, 1920


def ffmpeg_bin() -> str:
    exe = os.environ.get("YTA_FFMPEG") or shutil.which("ffmpeg")
    if exe:
        return exe
    try:  # pip fallback, handy on desktops
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    raise Fail("ffmpeg not found. In Termux run:  pkg install -y ffmpeg")


def run_ff(args: list[str], quiet: bool = True) -> None:
    cmd = [ffmpeg_bin(), "-hide_banner", "-nostdin", "-y"]
    if quiet:
        cmd += ["-loglevel", "error"]
    cmd += args
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        tail = (proc.stderr or "").strip().splitlines()[-12:]
        raise Fail("ffmpeg failed:\n  " + "\n  ".join(tail))


def slugify(text: str, limit: int = 48) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower()).strip("-")
    return (s[:limit].rstrip("-")) or "video"


def new_run_dir(topic: str) -> Path:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    d = OUT / f"{stamp}-{slugify(topic, 40)}"
    (d / "scenes").mkdir(parents=True, exist_ok=True)
    return d


def write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def split_sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", text)
    out: list[str] = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        # keep scenes digestible: split very long sentences on commas
        if len(p.split()) > 26:
            chunks = re.split(r",\s+", p)
            buf = ""
            for ch in chunks:
                cand = (buf + ", " + ch).strip(", ") if buf else ch
                if len(cand.split()) > 22 and buf:
                    out.append(buf.strip())
                    buf = ch
                else:
                    buf = cand
            if buf.strip():
                out.append(buf.strip())
        else:
            out.append(p)
    return out


def norm_word(w: str) -> str:
    return re.sub(r"[^\w']+", "", w, flags=re.UNICODE).lower()
