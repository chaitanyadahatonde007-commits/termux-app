"""Recurring jobs: a built-in scheduler plus Android JobScheduler handoff.

Two ways to run things on a schedule, because phones make this awkward:

  ai run            a foreground loop. Accurate to the minute. Needs Termux
                    open (pair it with termux-wake-lock).
  ai job install    hands the job to Android's JobScheduler via Termux:API, so
                    it survives reboots and Termux being closed. Android
                    decides exact timing; the minimum period is 15 minutes.
"""
from __future__ import annotations

import time
from pathlib import Path

from . import termux
from .earn import TASKS, run_task
from .util import (Fail, JOBDIR, JOBS_PATH, append_log, dim, log, ok,
                   read_json, warn, write_json)


def load_jobs() -> list[dict]:
    return read_json(JOBS_PATH, []) or []


def save_jobs(jobs: list[dict]) -> None:
    write_json(JOBS_PATH, jobs)


def add_job(name: str, task: str, text: str, when: str, *,
            enabled: bool = True) -> dict:
    if task not in TASKS:
        raise Fail(f"Unknown task '{task}'. Available: {', '.join(sorted(TASKS))}")
    _validate_when(when)
    jobs = load_jobs()
    if any(j["name"] == name for j in jobs):
        raise Fail(f"A job named '{name}' already exists. Remove it first.")
    job = {
        "name": name,
        "task": task,
        "input": text,
        "when": when,
        "enabled": enabled,
        "created": time.strftime("%Y-%m-%d %H:%M"),
        "last_run": "",
        "runs": 0,
    }
    jobs.append(job)
    save_jobs(jobs)
    return job


def remove_job(name: str) -> bool:
    jobs = load_jobs()
    left = [j for j in jobs if j["name"] != name]
    if len(left) == len(jobs):
        return False
    save_jobs(left)
    # tidy up any generated runner
    p = JOBDIR / f"{name}.sh"
    if p.exists():
        p.unlink()
    return True


def _validate_when(when: str) -> None:
    """when := HH:MM | every:N(m|h) | hourly | daily"""
    w = when.strip().lower()
    if w in ("hourly", "daily"):
        return
    if w.startswith("every:"):
        spec = w.split(":", 1)[1]
        if not spec[:-1].isdigit() or spec[-1] not in "mh":
            raise Fail("Use every:30m or every:2h")
        return
    parts = w.split(":")
    if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
        if 0 <= int(parts[0]) < 24 and 0 <= int(parts[1]) < 60:
            return
    raise Fail(f"Bad schedule '{when}'. Use HH:MM, every:30m, every:2h, hourly or daily.")


def period_ms(when: str) -> int:
    w = when.strip().lower()
    if w == "hourly":
        return 3_600_000
    if w == "daily":
        return 86_400_000
    if w.startswith("every:"):
        spec = w.split(":", 1)[1]
        n = int(spec[:-1])
        return n * (3_600_000 if spec[-1] == "h" else 60_000)
    return 86_400_000       # a specific HH:MM is checked daily


def due(job: dict, now: time.struct_time) -> bool:
    when = job["when"].strip().lower()
    hhmm = time.strftime("%H:%M", now)
    today = time.strftime("%Y-%m-%d", now)
    last = job.get("last_run", "")

    if when == "hourly":
        return not last.startswith(time.strftime("%Y-%m-%d %H", now))
    if when == "daily":
        return not last.startswith(today)
    if when.startswith("every:"):
        if not last:
            return True
        try:
            prev = time.mktime(time.strptime(last, "%Y-%m-%d %H:%M"))
        except ValueError:
            return True
        return (time.mktime(now) - prev) * 1000 >= period_ms(when) - 30_000
    # explicit HH:MM
    return hhmm == when and not last.startswith(today)


def execute(cfg: dict, job: dict) -> tuple[bool, str]:
    from .offline import for_task
    name = job["name"]
    log(f"Running job '{name}' ({job['task']})")
    try:
        out, path = run_task(cfg, job["task"], job["input"],
                             offline_fn=for_task(job["task"]))
        job["last_run"] = time.strftime("%Y-%m-%d %H:%M")
        job["runs"] = int(job.get("runs", 0)) + 1
        append_log("jobs.log", f"{name} OK -> {path}")
        ok(f"'{name}' done -> {path}")
        termux.announce(cfg, f"aiauto: {name}",
                        f"{job['task']} finished. Saved to {Path(path).name}")
        return True, str(path)
    except Exception as e:
        append_log("jobs.log", f"{name} FAILED {type(e).__name__}: {e}")
        warn(f"'{name}' failed: {e}")
        termux.announce(cfg, f"aiauto: {name} failed", str(e)[:200])
        return False, str(e)


def run_loop(cfg: dict, once: bool = False) -> int:
    jobs = load_jobs()
    active = [j for j in jobs if j.get("enabled", True)]
    if not active:
        warn("No enabled jobs. Add one:  ai job add morning content \"my niche\" 09:00")
        return 1

    log(f"Scheduler started with {len(active)} job(s). Ctrl+C to stop.")
    for j in active:
        dim(f"{j['name']:<16} {j['task']:<10} {j['when']}")
    if not once:
        dim("Tip: run `termux-wake-lock` so Android doesn't sleep this.")

    while True:
        now = time.localtime()
        jobs = load_jobs()
        changed = False
        for job in jobs:
            if not job.get("enabled", True):
                continue
            if due(job, now):
                execute(cfg, job)
                changed = True
        if changed:
            save_jobs(jobs)
        if once:
            return 0
        time.sleep(30)


# --------------------------------------------------------------- android job
RUNNER = """#!/data/data/com.termux/files/usr/bin/bash
# Generated by aiauto. Runs one scheduled job, then exits.
export PATH="$PREFIX/bin:$PATH"

# The log directory must exist before the redirect below, otherwise the job
# dies here with nothing written and no way to tell why.
LOGDIR="${{AIAUTO_HOME:-$HOME/.aiauto}}/logs"
mkdir -p "$LOGDIR" || exit 1

cd "{repo}" || {{
    echo "[$(date)] aiauto: repo missing at {repo}" >> "$LOGDIR/job-{name}.log"
    exit 1
}}

# Keep the log from growing without bound on a phone.
LOG="$LOGDIR/job-{name}.log"
if [ -f "$LOG" ] && [ "$(wc -c < "$LOG")" -gt 1000000 ]; then
    tail -c 200000 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"
fi

exec python3 ai.py job run-once --name {name} >> "$LOG" 2>&1
"""


def write_runner(name: str, repo: Path) -> Path:
    JOBDIR.mkdir(parents=True, exist_ok=True)
    p = JOBDIR / f"{name}.sh"
    p.write_text(RUNNER.format(repo=str(repo), name=name), encoding="utf-8")
    p.chmod(0o700)
    return p


def install_android(cfg: dict, name: str, repo: Path) -> tuple[bool, str]:
    jobs = load_jobs()
    job = next((j for j in jobs if j["name"] == name), None)
    if not job:
        raise Fail(f"No job named '{name}'. See: ai job list")
    script = write_runner(name, repo)
    job_id = abs(hash(name)) % 90000 + 1000
    okd, msg = termux.job_schedule(script, job_id=job_id,
                                   period_ms=period_ms(job["when"]))
    if okd:
        job["android_job_id"] = job_id
        save_jobs(jobs)
    return okd, msg
