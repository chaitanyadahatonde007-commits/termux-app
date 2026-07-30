"""Agent mode: the model proposes shell commands, you stay in control.

Safety model (policy set in config.agent.policy):
  confirm    every command needs Enter
  allowlist  known-read-only commands run automatically, everything else asks
  yes        run without asking (for unattended jobs — use deliberately)

Even on "yes", the hard blocklist below is never bypassed. Those patterns are
refused outright, because no automation convenience is worth `rm -rf ~`.
"""
from __future__ import annotations

import re
import shlex
import subprocess

from .client import complete
from .parsing import parse_json
from .util import Fail, bold, dim, err, log, ok, truncate, warn

# Commands that only read. Safe to run unattended under the allowlist policy.
READ_ONLY = {
    "ls", "pwd", "cat", "head", "tail", "wc", "grep", "rg", "find", "file",
    "stat", "du", "df", "date", "whoami", "uname", "echo", "which", "type",
    "env", "printenv", "sort", "uniq", "cut", "awk", "sed", "tr", "basename",
    "dirname", "realpath", "readlink", "diff", "cmp", "tree", "jq", "column",
    "less", "more", "nl", "tac", "seq", "expr", "test", "true", "false",
    "git", "python", "python3", "pip", "node", "npm", "ffprobe", "termux-info",
    "termux-battery-status", "termux-wifi-connectioninfo", "curl", "wget",
}

# Refused under every policy. Ordered roughly by how bad the accident is.
BLOCKED = [
    (r"\brm\s+(-[a-zA-Z]*\s+)*-[a-zA-Z]*[rf]", "recursive/forced delete"),
    (r":\(\)\s*\{.*\};\s*:", "fork bomb"),
    (r"\bmkfs\b|\bfdisk\b|\bparted\b", "disk formatting"),
    (r"\bdd\s+.*of=/dev/", "raw device write"),
    (r">\s*/dev/(sd|mmcblk|block)", "raw device write"),
    (r"\bchmod\s+(-R\s+)?000\b", "locking yourself out"),
    (r"\bshutdown\b|\breboot\b|\bhalt\b|\bpoweroff\b", "power control"),
    (r"\bpkill\s+-9\s+-1|\bkillall5\b", "kill everything"),
    (r"curl[^|]*\|\s*(ba)?sh", "piping the internet into a shell"),
    (r"wget[^|]*\|\s*(ba)?sh", "piping the internet into a shell"),
    (r"\bsu\b\s|\bsudo\s+rm", "privileged destruction"),
    (r"\bhistory\s+-c|\brm\s+.*\.bash_history", "erasing your own history"),
    (r"\bgit\s+push\s+.*--force", "force push"),
    (r"\bgit\s+reset\s+--hard", "discarding uncommitted work"),
]

SYSTEM = """You are an automation agent running inside Termux on an Android phone.

You accomplish the user's goal by proposing shell commands one at a time.
You can automate Android phone tasks (via Termux:API) and website/app tasks (via curl, python, or web APIs).

Reply with JSON only:
{"thought": "one short sentence on your reasoning",
 "command": "the shell command to run",
 "done": false,
 "answer": ""}

Rules:
- ONE command per reply. Wait for its output before deciding the next.
- Prefer read-only inspection before you change anything.
- When the goal is achieved set done=true, command="" and put the result in answer.
- If the goal cannot be achieved, set done=true and explain why in answer.
- Termux paths: $PREFIX=/data/data/com.termux/files/usr, $HOME=/data/data/com.termux/files/home
- Use `pkg install -y <p>` for packages, never apt-get.
- For Android automation, use termux-api CLI commands when available:
  * Battery: termux-battery-status
  * SMS: termux-sms-list, termux-sms-send -n NUMBER "msg"
  * Notifications: termux-notification --title "..." --content "..."
  * TTS & Audio: termux-tts-speak "...", termux-vibrate
  * Clipboard: termux-clipboard-get, termux-clipboard-set
  * Sensors/Location: termux-location, termux-wifi-connectioninfo
- For Web/App automation: use curl -sL <url>, python -c "...", jq, or HTTP API requests.
- Never use rm -rf, never format disks, never pipe curl into sh.
- Keep commands short and single-purpose."""


def is_blocked(cmd: str) -> str | None:
    for pattern, why in BLOCKED:
        if re.search(pattern, cmd):
            return why
    return None


def first_word(cmd: str) -> str:
    try:
        parts = shlex.split(cmd)
    except ValueError:
        parts = cmd.split()
    for p in parts:
        if "=" in p and not p.startswith("-"):
            continue           # skip VAR=value prefixes
        return p.split("/")[-1]
    return ""


def is_read_only(cmd: str) -> bool:
    """Conservative: every segment of a pipeline must be a known reader, and
    no redirection may write to a file."""
    if re.search(r"(?<![0-9])>{1,2}(?!&)", cmd):
        return False
    segments = re.split(r"\||;|&&|\|\|", cmd)
    for seg in segments:
        seg = seg.strip()
        if not seg:
            continue
        w = first_word(seg)
        if w not in READ_ONLY:
            return False
        # git and pip have plenty of write subcommands
        if w == "git" and re.search(r"\b(push|commit|reset|clean|rebase|merge|checkout)\b", seg):
            return False
        if w in ("pip", "npm") and re.search(r"\b(install|uninstall|update)\b", seg):
            return False
        if w in ("python", "python3", "node") and not re.search(r"--version|-V\b", seg):
            return False
    return True


def approve(cmd: str, policy: str) -> bool:
    why = is_blocked(cmd)
    if why:
        err(f"Refused ({why}): {cmd}")
        return False
    if policy == "yes":
        return True
    if policy == "allowlist" and is_read_only(cmd):
        dim(f"auto-approved (read-only): {cmd}")
        return True
    if policy == "web":
        from .webui import request_web_approval
        assessment = "Read-Only safe" if is_read_only(cmd) else "Modifies File/System/Network"
        dim(f"Waiting for Web UI approval: {cmd}")
        return request_web_approval(cmd, assessment)
    print()
    print(f"  {bold('Run this?')}  {cmd}")
    try:
        resp = input("  [Enter]=yes  n=skip  q=quit : ").strip().lower()
    except EOFError:
        # non-interactive and not allowlisted: refuse rather than guess
        warn("no TTY to confirm — skipping. Use --yes for unattended runs.")
        return False
    if resp in ("q", "quit"):
        raise KeyboardInterrupt
    return resp in ("", "y", "yes")


def run_cmd(cmd: str, timeout: int = 120) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                           timeout=timeout)
        out = (p.stdout or "") + (("\n[stderr]\n" + p.stderr) if p.stderr else "")
        return p.returncode, out.strip()
    except subprocess.TimeoutExpired:
        return 124, f"[timed out after {timeout}s]"
    except Exception as e:
        return 1, f"[failed to run: {e}]"


def run_agent(cfg: dict, goal: str, *, policy: str | None = None,
              max_steps: int | None = None, tier: str | None = None,
              web_task_entry: dict | None = None) -> str:
    acfg = cfg.get("agent") or {}
    policy = policy or acfg.get("policy", "allowlist")
    max_steps = max_steps or int(acfg.get("max_steps", 8))
    tier = tier or acfg.get("tier", "code")

    if policy not in ("confirm", "allowlist", "yes", "web"):
        raise Fail(f"Unknown agent policy '{policy}' (confirm|allowlist|yes|web)")

    log(f"Goal: {goal}")
    dim(f"policy={policy}  max_steps={max_steps}")

    transcript: list[dict] = []
    for step in range(1, max_steps + 1):
        context = "\n\n".join(
            f"$ {t['cmd']}\n(exit {t['rc']})\n{truncate(t['out'], 1500)}"
            for t in transcript[-4:]
        )
        prompt = f"Goal: {goal}\n"
        if context:
            prompt += f"\nCommands run so far:\n{context}\n"
        prompt += "\nWhat is the next single command? JSON only."

        r = complete(cfg, prompt, system=SYSTEM, tier=tier,
                     max_tokens=500, temperature=0.2, json_mode=True, quiet=True)
        try:
            data = parse_json(r.text)
        except Fail:
            warn("model returned unusable JSON — stopping")
            if web_task_entry:
                web_task_entry["logs"].append({"type": "out", "text": "Model returned unusable JSON — stopping"})
            return r.text

        thought = str(data.get("thought") or "").strip()
        cmd = str(data.get("command") or "").strip()
        done = bool(data.get("done"))
        answer = str(data.get("answer") or "").strip()

        if thought:
            dim(f"[{step}/{max_steps}] {thought}")
            if web_task_entry:
                web_task_entry["logs"].append({"type": "thought", "text": f"[{step}/{max_steps}] {thought}"})
        if done or not cmd:
            if answer:
                print()
                print(answer)
                if web_task_entry:
                    web_task_entry["logs"].append({"type": "out", "text": f"Result: {answer}"})
            return answer or "(agent finished with no answer)"

        if not approve(cmd, policy):
            transcript.append({"cmd": cmd, "rc": 126, "out": "[skipped by user]"})
            if web_task_entry:
                web_task_entry["logs"].append({"type": "out", "text": f"[Skipped command by user]: {cmd}"})
            continue

        rc, out = run_cmd(cmd)
        transcript.append({"cmd": cmd, "rc": rc, "out": out})
        if web_task_entry:
            web_task_entry["logs"].append({"type": "cmd", "text": f"$ {cmd} (exit {rc})"})
            if out:
                web_task_entry["logs"].append({"type": "out", "text": truncate(out, 1000)})
        if out:
            print(truncate(out, 2000))
        if rc != 0:
            dim(f"exit {rc}")

    warn(f"Stopped after {max_steps} steps. Re-run with --steps N for more.")
    return "(max steps reached)"
