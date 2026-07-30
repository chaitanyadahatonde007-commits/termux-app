#!/usr/bin/env python3
"""ai — every free AI model, and automation that earns, from your phone.

  ai "question"                 ask the best free model that has quota
  ai setup                      guided first-run setup
  ai keys                       list free providers and add keys
  ai earn                       show the money tasks
  ai proposal "<job post>"      win freelance work
  ai do "<goal>"                agent mode: model proposes, you approve
  ai job add ...                schedule recurring work
  ai widget add ...             one-tap home screen shortcuts

Everything here runs on free tiers. Nothing needs a credit card.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from aiauto import providers as P                                    # noqa: E402
from aiauto import termux as TX                                      # noqa: E402
from aiauto.client import (chain_for, clear_cooldowns, complete,     # noqa: E402
                           configured, provider_key, provider_cfg,
                           _cooling)
from aiauto.earn import TASKS, WORK, run_task                        # noqa: E402
from aiauto.offline import for_task                                  # noqa: E402
from aiauto.util import (Fail, HOME, bold,                            # noqa: E402
                         dim, ensure_home, err, human_secs, is_termux,
                         load_config, log, ok, read_json, read_stdin_if_piped,
                         save_config, warn)

REPO = Path(__file__).resolve().parent


# ---------------------------------------------------------------- ask / chat
def cmd_ask(args, cfg):
    piped = read_stdin_if_piped()
    question = " ".join(args.text or []).strip()
    if piped:
        question = f"{question}\n\n{piped}".strip() if question else piped.strip()
    if not question:
        err("Nothing to ask. Try:  ai \"explain X\"   or   cat file | ai summarise")
        return 1

    t0 = time.time()
    r = complete(cfg, question, tier=args.tier, provider=args.provider,
                 system=args.system or "", max_tokens=args.tokens,
                 offline_fn=for_task("generic"))
    print(r.text)
    if not args.quiet:
        print()
        dim(f"{r.provider}/{r.model} · {human_secs(time.time() - t0)}")
    if args.copy:
        TX.clipboard_set(r.text) and dim("copied to clipboard")
    if args.speak:
        TX.speak(r.text)
    return 0


# ------------------------------------------------------------------- earning
def cmd_earn(args, cfg):
    print()
    print(bold("  Money tasks") + " — each turns effort into something sendable")
    print()
    for name, (_fn, desc) in TASKS.items():
        print(f"  {bold(name):<22} {desc}")
    print()
    print("  Usage:")
    print("    ai proposal \"<paste the job post>\"")
    print("    cat post.txt | ai proposal")
    print("    ai gigs \"python automation\"")
    print("    ai ideas \"student, 2 hours a day, phone only\"")
    print()
    print("  Everything is saved to ~/.aiauto/work/<date>/")
    print()
    prof = cfg.get("profile") or {}
    if not prof.get("skills"):
        warn("Set your profile so output is personalised:  ai profile")
    return 0


def cmd_task(args, cfg):
    """Dispatcher for every earn task."""
    task = args._task
    piped = read_stdin_if_piped()
    text = " ".join(args.text or []).strip()
    if piped:
        text = f"{text}\n\n{piped}".strip() if text else piped.strip()
    if not text and args.clip:
        text = TX.clipboard_get().strip()
        if text:
            dim(f"read {len(text)} chars from clipboard")

    if not text:
        _, desc = TASKS[task]
        err(f"'{task}' — {desc}")
        print(f"\n  ai {task} \"your text here\"")
        print(f"  cat file.txt | ai {task}")
        print(f"  ai {task} --clip          (use the clipboard)")
        return 1

    t0 = time.time()
    out, path = run_task(cfg, task, text, offline_fn=for_task(task))
    print()
    print(out)
    print()
    dim(f"saved: {path}  ·  {human_secs(time.time() - t0)}")
    if args.copy:
        TX.clipboard_set(out) and dim("copied to clipboard")
    return 0


# ---------------------------------------------------------------------- keys
def cmd_keys(args, cfg):
    if args.action in (None, "list"):
        print()
        print(bold("  Free AI providers") + " — add as many as you like; "
              "aiauto fails over between them")
        print()
        rows = []
        for name in P.DEFAULT_CHAIN:
            p = P.PROVIDERS[name]
            has = configured(name, cfg)
            mark = "✓" if has else " "
            card = "" if not p.get("cc") else " [card]"
            rows.append((mark, name, p["label"], p["free"] + card))
        for mark, name, label, free in rows:
            colour = "\033[32m" if mark == "✓" else "\033[2m"
            reset = "\033[0m" if sys.stdout.isatty() else ""
            if not sys.stdout.isatty():
                colour = ""
            print(f"  {colour}{mark}{reset} {bold(name):<24} {label}")
            print(f"      {free}")
        print()
        print("  Add one:   ai keys add groq")
        print("  Remove:    ai keys remove groq")
        print()
        n = sum(1 for name in P.DEFAULT_CHAIN
                if configured(name, cfg) and name != "offline")
        if n == 0:
            warn("No keys yet. Start with Groq (no card, 1000 req/day):  ai keys add groq")
        else:
            ok(f"{n} provider(s) ready.")
        return 0

    name = args.provider
    if not name or name not in P.PROVIDERS:
        err(f"Which provider? One of: {', '.join(P.DEFAULT_CHAIN)}")
        return 1
    p = P.PROVIDERS[name]

    if args.action == "remove":
        provs = cfg.setdefault("providers", {})
        if provs.pop(name, None) is None:
            warn(f"No stored key for {name}")
        else:
            save_config(cfg)
            ok(f"Removed {name}")
        return 0

    # add / set
    print()
    print(f"  {bold(p['label'])}")
    print(f"  {p['free']}")
    print(f"  Get a key: {p['signup']}")
    if p.get("cc"):
        warn("  This provider asks for a card even on the free tier.")
    if p.get("commercial") is False:
        warn("  Free tier is non-commercial — check the terms before selling output.")
    print()
    if p.get("local"):
        ok(f"{name} is local — no key needed. Just make sure the server is running.")
        return 0

    try:
        key = input("  Paste the key (blank to cancel): ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return 1
    if not key:
        warn("Cancelled.")
        return 1

    provs = cfg.setdefault("providers", {}).setdefault(name, {})
    provs["api_key"] = key
    for extra in p.get("needs") or []:
        val = input(f"  {extra}: ").strip()
        if val:
            provs[extra] = val
    save_config(cfg)
    ok(f"Saved to {HOME/'config.json'} (permissions 600)")

    log("Testing...")
    try:
        r = complete(cfg, "Reply with exactly: OK", provider=name,
                     max_tokens=20, quiet=True)
        ok(f"{name} works — {r.model} said: {r.text.strip()[:40]}")
    except Fail as e:
        warn(f"Saved, but the test call failed:\n  {e}")
    return 0


def cmd_providers(args, cfg):
    for name in P.DEFAULT_CHAIN:
        p = P.PROVIDERS[name]
        state = "ready" if configured(name, cfg) else "no key"
        cool = _cooling(name)
        if cool:
            state = f"cooling {int(cool)}s"
        print(f"{name:<14} {state:<14} {p['label']}")
        if args.verbose:
            for tier in P.TIERS:
                print(f"    {tier:<6} {p['models'][tier]}")
    return 0


def cmd_models(args, cfg):
    name = args.provider
    if args.refresh:
        targets = [name] if name else [
            n for n in P.DEFAULT_CHAIN if configured(n, cfg)
            and not P.PROVIDERS[n].get("local")]
        for n in targets:
            try:
                models = P.list_models(n, provider_cfg(n, cfg))
                P.cache_models(n, models)
                ok(f"{n}: {len(models)} models")
            except Exception as e:
                warn(f"{n}: {e}")
        return 0

    if not name:
        err("Which provider?  ai models groq   |   ai models --refresh")
        return 1
    models = P.cached_models(name)
    if not models:
        log("No cache yet, fetching...")
        try:
            models = P.list_models(name, provider_cfg(name, cfg))
            P.cache_models(name, models)
        except Exception as e:
            raise Fail(f"Could not list models for {name}: {e}")
    for m in models:
        print(m)
    dim(f"{len(models)} models")
    return 0


# --------------------------------------------------------------------- agent
def cmd_do(args, cfg):
    from aiauto.agent import run_agent
    goal = " ".join(args.goal or []).strip()
    if not goal:
        err("What should I do?   ai do \"find the 5 biggest files in ~\"")
        return 1
    policy = "web" if args.web else ("yes" if args.yes else ("confirm" if args.confirm else None))
    run_agent(cfg, goal, policy=policy, max_steps=args.steps, tier=args.tier)
    return 0


def cmd_webui(args, cfg):
    from aiauto.webui import serve_webui
    return serve_webui(cfg, host=args.host, port=args.port)


def cmd_local(args, cfg):
    from aiauto.webui import handle_local_cmd
    return handle_local_cmd(args, cfg)


# ---------------------------------------------------------------------- jobs
def cmd_job(args, cfg):
    from aiauto import jobs as J

    if args.job_action == "list":
        js = J.load_jobs()
        if not js:
            print("No jobs yet.")
            print("  ai job add daily-content content \"my niche\" 09:00")
            return 0
        print()
        for j in js:
            state = "on " if j.get("enabled", True) else "off"
            last = j.get("last_run") or "never"
            print(f"  [{state}] {bold(j['name']):<20} {j['task']:<10} "
                  f"{j['when']:<10} runs={j.get('runs',0):<4} last={last}")
            dim(f"        {j['input'][:70]}")
        print()
        return 0

    if args.job_action == "add":
        job = J.add_job(args.name, args.task, args.input, args.when)
        ok(f"Job '{job['name']}' added: {job['task']} at {job['when']}")
        print()
        print("  Run the scheduler in the foreground:")
        print("    termux-wake-lock && python ai.py run")
        print("  Or hand it to Android so it survives reboots:")
        print(f"    python ai.py job install {job['name']}")
        return 0

    if args.job_action == "remove":
        if J.remove_job(args.name):
            ok(f"Removed '{args.name}'")
            return 0
        err(f"No job named '{args.name}'")
        return 1

    if args.job_action == "run-once":
        js = J.load_jobs()
        job = next((j for j in js if j["name"] == args.name), None)
        if not job:
            err(f"No job named '{args.name}'")
            return 1
        okd, _ = J.execute(cfg, job)
        J.save_jobs(js)
        return 0 if okd else 1

    if args.job_action == "install":
        okd, msg = J.install_android(cfg, args.name, REPO)
        if okd:
            ok(f"'{args.name}' handed to Android JobScheduler")
            dim("Android decides exact timing; minimum period is 15 minutes.")
        else:
            err(msg)
            return 1
        return 0

    if args.job_action == "pending":
        out = TX.job_list()
        print(out or "No pending Android jobs (or Termux:API not installed).")
        return 0

    return 1


def cmd_run(args, cfg):
    from aiauto import jobs as J
    if is_termux() and not args.once:
        TX.wake_lock(True)
    try:
        return J.run_loop(cfg, once=args.once)
    finally:
        if is_termux() and not args.once:
            TX.wake_lock(False)


# -------------------------------------------------------------------- widget
def cmd_widget(args, cfg):
    if args.widget_action == "list":
        ws = TX.list_widgets()
        if not ws:
            print("No widgets yet.  ai widget add ideas")
            return 0
        for w in ws:
            print(f"  {w.name}")
        dim(f"in {TX.WIDGET_DIR}")
        return 0

    if args.widget_action == "add":
        task = args.task
        if task not in TASKS and task != "run":
            err(f"Unknown task '{task}'. One of: {', '.join(sorted(TASKS))}, run")
            return 1
        if task == "run":
            body = f'python3 "{REPO}/ai.py" run --once'
            name = args.name or "aiauto-run-jobs"
        else:
            # clipboard-driven: copy text on your phone, tap the widget
            body = (f'TEXT="$(termux-clipboard-get)"\n'
                    f'python3 "{REPO}/ai.py" {task} --copy "$TEXT"\n'
                    f'termux-notification --title "aiauto: {task}" '
                    f'--content "Done — result copied to clipboard"\n'
                    f'echo; echo "Press enter to close"; read')
            name = args.name or f"ai-{task}"
        p = TX.install_widget(name, body, workdir=str(REPO))
        ok(f"Widget '{name}' created")
        dim(str(p))
        print()
        print("  Add the Termux:Widget app, then long-press your home screen")
        print("  -> Widgets -> Termux -> pick this shortcut.")
        if task != "run":
            print(f"  Copy any text, tap '{name}', get the result in your clipboard.")
        return 0

    if args.widget_action == "remove":
        p = TX.widget_path(args.name)
        if p.exists():
            p.unlink()
            ok(f"Removed {args.name}")
            return 0
        err(f"No widget named '{args.name}'")
        return 1
    return 1


# ------------------------------------------------------------------- profile
def cmd_profile(args, cfg):
    prof = cfg.setdefault("profile", {})
    fields = [
        ("name", "Your name"),
        ("skills", "Your skills (comma separated)"),
        ("niche", "Your niche / industry"),
        ("hourly_rate", "Your hourly rate (number only)"),
        ("currency", "Currency (INR/USD/EUR)"),
        ("portfolio", "Portfolio or profile link"),
    ]
    if args.show:
        for k, label in fields:
            print(f"  {label:<34} {prof.get(k) or '-'}")
        return 0

    print()
    print("  This personalises every money task. Enter to keep the current value.")
    print()
    for k, label in fields:
        cur = prof.get(k, "")
        try:
            val = input(f"  {label} [{cur}]: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 1
        if val:
            prof[k] = val
    save_config(cfg)
    ok("Profile saved.")
    return 0


# -------------------------------------------------------------------- status
def cmd_status(args, cfg):
    print()
    print(bold("  Providers"))
    ready = 0
    for name in P.DEFAULT_CHAIN:
        if P.PROVIDERS[name].get("local") or name == "offline":
            continue
        if configured(name, cfg):
            ready += 1
            cool = _cooling(name)
            state = f"cooling down {int(cool//60)}m" if cool else "ready"
            print(f"    {name:<14} {state}")
    if not ready:
        warn("    none configured — run: ai keys add groq")

    usage = read_json(HOME / "usage.json", {}) or {}
    today = time.strftime("%Y-%m-%d")
    if usage.get(today):
        print()
        print(bold(f"  Usage today ({today})"))
        for prov, row in sorted(usage[today].items()):
            print(f"    {prov:<14} {row['calls']:>4} calls  "
                  f"{row['chars']//1000:>5}k chars")

    from aiauto import jobs as J
    js = J.load_jobs()
    if js:
        print()
        print(bold("  Jobs"))
        for j in js:
            print(f"    {j['name']:<18} {j['when']:<10} runs={j.get('runs',0)}")

    if WORK.exists():
        days = sorted(WORK.iterdir())[-1:]
        if days:
            files = list(days[0].glob("*.md"))
            print()
            print(bold("  Recent work"))
            print(f"    {len(files)} file(s) in {days[0]}")
    print()
    return 0


def cmd_doctor(args, cfg):
    print()
    print(bold("  Environment"))
    print(f"    python        {sys.version.split()[0]}")
    print(f"    config        {cfg['_path']}")
    print(f"    data dir      {HOME}")

    print()
    print(bold("  Termux integration"))
    for label, good, hint in TX.doctor():
        mark = "✓" if good else "·"
        print(f"    {mark} {label:<16} {'' if good else hint}")

    print()
    print(bold("  Providers"))
    n = 0
    for name in P.DEFAULT_CHAIN:
        if name == "offline":
            continue
        if configured(name, cfg):
            n += 1
            print(f"    ✓ {name}")
    if n == 0:
        warn("    No providers configured.")
        print("    Fix:  ai keys add groq      (free, no card, 1000 req/day)")
    else:
        ok(f"    {n} provider(s) ready — failover active")

    print()
    if args.test and n:
        log("Live test across the chain...")
        try:
            r = complete(cfg, "Reply with exactly: OK", max_tokens=20)
            ok(f"{r.provider}/{r.model} responded in {human_secs(r.secs)}")
        except Fail as e:
            err(str(e))
            return 1
    return 0


def cmd_setup(args, cfg):
    print()
    print(bold("  aiauto setup"))
    print("  Free AI models + automation that earns. No credit card needed.")
    print()

    ensure_home()
    ok(f"Data directory: {HOME}")

    have = [n for n in P.DEFAULT_CHAIN
            if configured(n, cfg) and not P.PROVIDERS[n].get("local")]
    if have:
        ok(f"Providers already configured: {', '.join(have)}")
    else:
        print()
        print("  Step 1 — get one free API key (2 minutes)")
        print()
        print(f"  {bold('Groq')} is the best starting point:")
        print("    · 1,000 requests/day free")
        print("    · no credit card")
        print("    · fastest inference available")
        print("    · https://console.groq.com/keys")
        print()
        print(f"  {bold('Google AI Studio')} for the biggest daily quota:")
        print("    · up to 1,500 requests/day free")
        print("    · https://aistudio.google.com/apikey")
        print()
        try:
            resp = input("  Add a key now? [Y/n]: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return 1
        if resp in ("", "y", "yes"):
            args2 = argparse.Namespace(action="add", provider="groq")
            cmd_keys(args2, cfg)
            cfg = load_config()

    print()
    print("  Step 2 — your profile (personalises every money task)")
    try:
        resp = input("  Fill it in now? [Y/n]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return 1
    if resp in ("", "y", "yes"):
        cmd_profile(argparse.Namespace(show=False), cfg)

    print()
    print(bold("  You're set. Try these:"))
    print()
    print("    ai \"explain compound interest simply\"")
    print("    ai ideas \"phone only, 2 hours a day\"")
    print("    ai gigs \"your skill here\"")
    print("    ai proposal \"<paste a job post>\"")
    print("    ai earn                    # all money tasks")
    print("    ai job add morning ideas \"my situation\" 09:00")
    print()
    return 0


def cmd_work(args, cfg):
    if not WORK.exists():
        print("No saved work yet.")
        return 0
    days = sorted(WORK.iterdir(), reverse=True)[:args.days]
    for d in days:
        files = sorted(d.glob("*.md"), reverse=True)
        if not files:
            continue
        print()
        print(bold(f"  {d.name}"))
        for f in files:
            size = f.stat().st_size
            print(f"    {f.name:<52} {size//1024}k")
    print()
    dim(f"in {WORK}")
    return 0


# ----------------------------------------------------------------------- cli
def build_parser():
    p = argparse.ArgumentParser(
        prog="ai", description="Every free AI model + automation that earns.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""examples:
  ai "why is the sky blue"           ask the best available free model
  cat log.txt | ai summarise         pipe anything in
  ai earn                            list the money tasks
  ai proposal "<job post>"           write a winning proposal
  ai gigs "video editing"            turn a skill into sellable packages
  ai do "clean up old downloads"     agent mode, you approve each step
  ai job add am ideas "my niche" 09:00 && ai run
""")
    p.add_argument("-c", "--config", help="path to config.json")
    p.add_argument("--tier", choices=P.TIERS, help="quality tier")
    p.add_argument("-p", "--provider", help="force one provider")
    sub = p.add_subparsers(dest="cmd")

    sp = sub.add_parser("setup", help="guided first-run setup")
    sp.set_defaults(fn=cmd_setup)

    sp = sub.add_parser("keys", help="manage free API keys")
    sp.add_argument("action", nargs="?", choices=["list", "add", "set", "remove"])
    sp.add_argument("provider", nargs="?")
    sp.set_defaults(fn=cmd_keys)

    sp = sub.add_parser("providers", help="list providers and their models")
    sp.add_argument("-v", "--verbose", action="store_true")
    sp.set_defaults(fn=cmd_providers)

    sp = sub.add_parser("models", help="list live models for a provider")
    sp.add_argument("provider", nargs="?")
    sp.add_argument("--refresh", action="store_true", help="re-fetch from the API")
    sp.set_defaults(fn=cmd_models)

    sp = sub.add_parser("earn", help="show the money tasks")
    sp.set_defaults(fn=cmd_earn)

    # one subcommand per money task
    for task, (_fn, desc) in TASKS.items():
        sp = sub.add_parser(task, help=desc)
        sp.add_argument("text", nargs="*")
        sp.add_argument("--clip", action="store_true", help="read input from clipboard")
        sp.add_argument("--copy", action="store_true", help="copy result to clipboard")
        sp.set_defaults(fn=cmd_task, _task=task)

    sp = sub.add_parser("do", help="agent mode: model proposes shell commands")
    sp.add_argument("goal", nargs="*")
    sp.add_argument("--web", action="store_true", help="use live Web UI permission gate")
    sp.add_argument("--yes", action="store_true", help="run without confirming")
    sp.add_argument("--confirm", action="store_true", help="confirm every command")
    sp.add_argument("--steps", type=int, help="max steps")
    sp.add_argument("--tier", dest="tier", choices=P.TIERS)
    sp.set_defaults(fn=cmd_do)

    sp = sub.add_parser("webui", help="start the interactive Web UI server")
    sp.add_argument("--port", type=int, default=8080, help="port to listen on (default: 8080)")
    sp.add_argument("--host", default="0.0.0.0", help="host to bind to (default: 0.0.0.0)")
    sp.set_defaults(fn=cmd_webui)

    sp = sub.add_parser("local", help="setup and manage local LLMs (Ollama / llama.cpp)")
    sp.add_argument("action", nargs="?", choices=["status", "setup", "test"], default="status")
    sp.set_defaults(fn=cmd_local)

    sp = sub.add_parser("job", help="scheduled recurring tasks")
    js = sp.add_subparsers(dest="job_action", required=True)
    a = js.add_parser("list"); a.set_defaults(fn=cmd_job)
    a = js.add_parser("add")
    a.add_argument("name"); a.add_argument("task"); a.add_argument("input")
    a.add_argument("when", help="HH:MM | every:30m | every:2h | hourly | daily")
    a.set_defaults(fn=cmd_job)
    a = js.add_parser("remove"); a.add_argument("name"); a.set_defaults(fn=cmd_job)
    a = js.add_parser("run-once"); a.add_argument("--name", required=True)
    a.set_defaults(fn=cmd_job)
    a = js.add_parser("install", help="hand to Android JobScheduler")
    a.add_argument("name"); a.set_defaults(fn=cmd_job)
    a = js.add_parser("pending", help="list Android jobs"); a.set_defaults(fn=cmd_job)

    sp = sub.add_parser("run", help="run the job scheduler")
    sp.add_argument("--once", action="store_true", help="run due jobs and exit")
    sp.set_defaults(fn=cmd_run)

    sp = sub.add_parser("widget", help="Termux:Widget home screen shortcuts")
    ws = sp.add_subparsers(dest="widget_action", required=True)
    a = ws.add_parser("list"); a.set_defaults(fn=cmd_widget)
    a = ws.add_parser("add")
    a.add_argument("task", help="a money task, or 'run' for the scheduler")
    a.add_argument("--name")
    a.set_defaults(fn=cmd_widget)
    a = ws.add_parser("remove"); a.add_argument("name"); a.set_defaults(fn=cmd_widget)

    sp = sub.add_parser("profile", help="your details, used by every task")
    sp.add_argument("--show", action="store_true")
    sp.set_defaults(fn=cmd_profile)

    sp = sub.add_parser("status", help="quota, jobs and recent work")
    sp.set_defaults(fn=cmd_status)

    sp = sub.add_parser("work", help="list saved output")
    sp.add_argument("--days", type=int, default=3)
    sp.set_defaults(fn=cmd_work)

    sp = sub.add_parser("doctor", help="check the setup")
    sp.add_argument("--test", action="store_true", help="make a live API call")
    sp.set_defaults(fn=cmd_doctor)

    sp = sub.add_parser("reset-limits", help="clear rate-limit cooldowns")
    sp.set_defaults(fn=lambda a, c: (clear_cooldowns(), ok("Cooldowns cleared"))[1] or 0)

    return p


def main():
    ensure_home()
    parser = build_parser()

    argv = sys.argv[1:]
    known = {"setup", "keys", "providers", "models", "earn", "do", "webui", "local", "job", "run",
             "widget", "profile", "status", "work", "doctor", "reset-limits",
             *TASKS}

    if not argv:
        parser.print_help()
        return 0

    # `ai "question"` and `ai -p groq --tier deep "question"` both mean "ask".
    # Pull the global flags off the front, then decide.
    ask = argparse.ArgumentParser(add_help=False)
    ask.add_argument("-c", "--config")
    ask.add_argument("--tier", choices=P.TIERS)
    ask.add_argument("-p", "--provider")
    ask.add_argument("-s", "--system")
    ask.add_argument("--tokens", type=int)
    ask.add_argument("-q", "--quiet", action="store_true")
    ask.add_argument("--copy", action="store_true")
    ask.add_argument("--speak", action="store_true")
    pre, rest = ask.parse_known_args(argv)

    if rest and rest[0] not in known and not rest[0].startswith("-"):
        if pre.provider and pre.provider not in P.PROVIDERS:
            err(f"Unknown provider '{pre.provider}'. See: ai providers")
            return 1
        args = argparse.Namespace(cmd="ask", fn=cmd_ask, text=rest, **vars(pre))
    else:
        args = parser.parse_args(argv)
        if not getattr(args, "fn", None):
            parser.print_help()
            return 0

    try:
        cfg = load_config(getattr(args, "config", None))
        return args.fn(args, cfg) or 0
    except Fail as e:
        err(str(e))
        return 1
    except KeyboardInterrupt:
        print()
        warn("stopped")
        return 130


if __name__ == "__main__":
    sys.exit(main())
