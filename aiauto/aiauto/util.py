"""Shared helpers: paths, colours, logging, config load/save, small text utils."""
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

# Everything mutable lives under ~/.aiauto so the repo stays clean and a
# `git pull` never clobbers your keys, jobs or history.
HOME = Path(os.environ.get("AIAUTO_HOME") or (Path.home() / ".aiauto"))
CONFIG_PATH = HOME / "config.json"
JOBS_PATH = HOME / "jobs.json"
SESSIONS = HOME / "sessions"
LOGS = HOME / "logs"
JOBDIR = HOME / "jobs"

C_RESET = "\033[0m"
C_DIM = "\033[2m"
C_OK = "\033[32m"
C_WARN = "\033[33m"
C_ERR = "\033[31m"
C_INFO = "\033[36m"
C_BOLD = "\033[1m"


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


def bold(msg: str) -> str:
    return _c(C_BOLD, msg)


class Fail(Exception):
    """Fatal, user-actionable error."""


DEFAULT_CONFIG = {
    # Which quality tier to use when you don't say: fast | deep | code | long
    "default_tier": "fast",
    # Per-provider settings, e.g. {"groq": {"api_key": "...", "model": "..."}}
    "providers": {},
    # Failover order. Empty = use providers.DEFAULT_CHAIN.
    "chain": [],
    "generation": {
        "temperature": 0.7,
        "max_tokens": 1200,
        "timeout": 120,
    },
    "agent": {
        "policy": "allowlist",     # confirm | allowlist | yes
        "max_steps": 8,
        "tier": "code",
    },
    "termux": {
        "notify": True,
        "speak": False,
        "vibrate": False,
    },
    "history": {
        "enabled": True,
        "max_turns": 20,
    },
    # Personalises every money task so output is ready to send, not generic.
    "profile": {
        "name": "",
        "skills": "",
        "hourly_rate": "",
        "currency": "INR",
        "portfolio": "",
        "timezone": "Asia/Kolkata",
        "niche": "",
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


def ensure_home() -> None:
    for d in (HOME, SESSIONS, LOGS, JOBDIR):
        d.mkdir(parents=True, exist_ok=True)
    # keys live here — keep them off other apps' radar where the FS allows it
    try:
        HOME.chmod(0o700)
    except OSError:
        pass


def load_config(path: str | os.PathLike | None = None) -> dict:
    p = Path(path) if path else CONFIG_PATH
    user: dict = {}
    if p.exists():
        try:
            user = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise Fail(f"{p} is not valid JSON: {e}") from e
    cfg = _deep_merge(DEFAULT_CONFIG, user)
    cfg["_path"] = str(p)
    return cfg


def save_config(cfg: dict, path: str | os.PathLike | None = None) -> Path:
    ensure_home()
    p = Path(path) if path else Path(cfg.get("_path") or CONFIG_PATH)
    out = {k: v for k, v in cfg.items() if not k.startswith("_")}
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(p)
    try:
        p.chmod(0o600)
    except OSError:
        pass
    return p


def read_json(path, default=None):
    p = Path(path)
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return default


def write_json(path, data) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(p)


def slugify(text: str, limit: int = 48) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", (text or "").strip().lower()).strip("-")
    return (s[:limit].rstrip("-")) or "item"


def is_termux() -> bool:
    return "com.termux" in (os.environ.get("PREFIX") or "") or Path(
        "/data/data/com.termux/files/usr"
    ).exists()


def have(binary: str) -> bool:
    return shutil.which(binary) is not None


def run(cmd: list[str], timeout: int = 60, cwd: str | None = None) -> tuple[int, str, str]:
    """Run a command, never raise. Returns (rc, stdout, stderr)."""
    try:
        p = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd,
        )
        return p.returncode, p.stdout, p.stderr
    except FileNotFoundError:
        return 127, "", f"{cmd[0]}: not found"
    except subprocess.TimeoutExpired:
        return 124, "", f"timed out after {timeout}s"


def human_secs(s: float) -> str:
    if s < 1:
        return f"{int(s * 1000)}ms"
    if s < 60:
        return f"{s:.1f}s"
    return f"{int(s // 60)}m{int(s % 60)}s"


def approx_tokens(text: str) -> int:
    """Rough token estimate — good enough for budgeting, no tokenizer needed."""
    return max(1, int(len(text or "") / 3.7))


def truncate(text: str, limit: int, note: str = "\n...[truncated]") -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + note


def stamp() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def append_log(name: str, line: str) -> None:
    ensure_home()
    try:
        with (LOGS / name).open("a", encoding="utf-8") as fh:
            fh.write(f"[{stamp()}] {line}\n")
    except OSError:
        pass


def read_stdin_if_piped() -> str:
    if sys.stdin is None or sys.stdin.isatty():
        return ""
    try:
        return sys.stdin.read()
    except (OSError, UnicodeDecodeError):
        return ""
