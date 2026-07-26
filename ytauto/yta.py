#!/usr/bin/env python3
"""ytauto CLI — run the whole YouTube pipeline from a phone.

  python yta.py doctor                 check the environment
  python yta.py topics -n 10           brainstorm topics
  python yta.py make                   make one video (no upload)
  python yta.py make -t "your topic"   make a video on a specific topic
  python yta.py make --upload          make and publish
  python yta.py batch -n 5 --upload    make and publish 5
  python yta.py upload <file.mp4> ...  upload an existing file
  python yta.py auth                   do the Google OAuth handshake only
  python yta.py loop                   run forever on the configured schedule
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ytauto.util import (Fail, ROOT, dim, err, ffmpeg_bin, load_config, log,  # noqa: E402
                         ok, read_json, warn)


def cmd_doctor(args, cfg):
    problems = 0
    print(f"python      {sys.version.split()[0]}")

    try:
        print(f"ffmpeg      {ffmpeg_bin()}")
    except Fail as e:
        err(str(e)); problems += 1

    for mod, hint in [
        ("edge_tts", "pip install edge-tts"),
        ("PIL", "pip install pillow"),
        ("googleapiclient", "pip install google-api-python-client google-auth-oauthlib google-auth-httplib2"),
    ]:
        try:
            __import__(mod)
            print(f"{mod:<11} ok")
        except ModuleNotFoundError:
            warn(f"{mod:<11} missing  ->  {hint}")
            if mod == "PIL":
                problems += 1

    print(f"\nconfig      {cfg['_path']}")
    print(f"niche       {cfg['channel']['niche']}")
    print(f"format      {cfg['channel']['format']}")
    print(f"llm         {cfg['llm']['provider']}"
          + ("" if cfg["llm"].get("api_key") or cfg["llm"]["provider"] in ("offline", "ollama")
             else "  (no api key -> offline templates)"))
    print(f"tts         {cfg['tts']['provider']} / {cfg['tts'].get('voice','')}")
    print(f"visuals     {cfg['visuals']['provider']}")
    print(f"upload      {'ENABLED -> ' + cfg['youtube']['privacy'] if cfg['youtube']['enabled'] else 'disabled'}")

    tok = Path(cfg["youtube"].get("token_file", "token.json"))
    sec = Path(cfg["youtube"].get("client_secrets", "client_secret.json"))
    print(f"oauth       secrets={'yes' if sec.exists() else 'NO'} token={'yes' if tok.exists() else 'no'}")

    print()
    if problems:
        err(f"{problems} blocking problem(s) above.")
        return 1
    ok("Environment looks good.")
    return 0


def cmd_topics(args, cfg):
    from ytauto import script_gen
    for i, t in enumerate(script_gen.pick_topics(cfg, args.n), 1):
        print(f"{i:2d}. {t}")
    return 0


def cmd_make(args, cfg):
    from ytauto.pipeline import make_video
    up = True if args.upload else (False if args.no_upload else None)
    r = make_video(cfg, args.topic, up)
    print()
    print(json.dumps({k: r[k] for k in ("title", "duration", "video", "thumbnail", "video_id")},
                     indent=2))
    return 0


def cmd_batch(args, cfg):
    from ytauto.pipeline import make_batch
    up = True if args.upload else (False if args.no_upload else None)
    rs = make_batch(cfg, args.n, up)
    print()
    ok(f"{len(rs)}/{args.n} videos completed")
    for r in rs:
        print(f"  - {r['title'][:60]:<62} {r['video']}")
    return 0 if rs else 1


def cmd_upload(args, cfg):
    from ytauto.upload import upload
    video = Path(args.video)
    if not video.exists():
        err(f"no such file: {video}")
        return 1
    meta_path = video.parent / "result.json"
    meta = {"title": args.title or video.stem, "description": args.description or "",
            "tags": (args.tags or "").split(",") if args.tags else []}
    if meta_path.exists() and not args.title:
        saved = read_json(meta_path)
        meta = {"title": saved["title"], "description": saved["description"],
                "tags": saved.get("tags", [])}
    thumb = args.thumbnail or str(video.parent / "thumbnail.jpg")
    upload(cfg, str(video), meta, thumb if Path(thumb).exists() else None)
    return 0


def cmd_auth(args, cfg):
    from ytauto.upload import get_service
    svc = get_service(cfg)
    resp = svc.channels().list(part="snippet,statistics", mine=True).execute()
    items = resp.get("items", [])
    if not items:
        warn("Authorised, but no channel found on this account.")
        return 1
    ch = items[0]
    ok(f"Authorised as: {ch['snippet']['title']}")
    st = ch.get("statistics", {})
    dim(f"subs={st.get('subscriberCount','?')} videos={st.get('videoCount','?')} views={st.get('viewCount','?')}")
    return 0


def cmd_loop(args, cfg):
    from ytauto.pipeline import make_video
    hours = cfg["schedule"].get("hours") or ["09:00"]
    log(f"Scheduler running. Slots: {', '.join(hours)}  (Ctrl+C to stop)")
    log("Keep Termux alive with:  termux-wake-lock")
    done: set[str] = set()
    while True:
        now = time.localtime()
        stamp = time.strftime("%Y-%m-%d", now)
        hhmm = time.strftime("%H:%M", now)
        for slot in hours:
            key = f"{stamp} {slot}"
            if hhmm == slot and key not in done:
                done.add(key)
                log(f"Slot {slot} — generating")
                try:
                    make_video(cfg, None, None)
                except Fail as e:
                    err(f"run failed: {e}")
                except Exception as e:
                    err(f"run crashed: {type(e).__name__}: {e}")
        if len(done) > 200:
            done = set(list(done)[-50:])
        time.sleep(20)


def main():
    p = argparse.ArgumentParser(prog="yta", description="Self-hosted YouTube automation")
    p.add_argument("-c", "--config", help="path to config.json")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor", help="check environment").set_defaults(fn=cmd_doctor)

    sp = sub.add_parser("topics", help="brainstorm topics")
    sp.add_argument("-n", type=int, default=10)
    sp.set_defaults(fn=cmd_topics)

    sp = sub.add_parser("make", help="produce one video")
    sp.add_argument("-t", "--topic")
    sp.add_argument("--upload", action="store_true")
    sp.add_argument("--no-upload", action="store_true")
    sp.set_defaults(fn=cmd_make)

    sp = sub.add_parser("batch", help="produce several videos")
    sp.add_argument("-n", type=int, default=3)
    sp.add_argument("--upload", action="store_true")
    sp.add_argument("--no-upload", action="store_true")
    sp.set_defaults(fn=cmd_batch)

    sp = sub.add_parser("upload", help="upload an existing mp4")
    sp.add_argument("video")
    sp.add_argument("--title")
    sp.add_argument("--description")
    sp.add_argument("--tags")
    sp.add_argument("--thumbnail")
    sp.set_defaults(fn=cmd_upload)

    sub.add_parser("auth", help="authorise YouTube").set_defaults(fn=cmd_auth)
    sub.add_parser("loop", help="run on schedule forever").set_defaults(fn=cmd_loop)

    args = p.parse_args()
    try:
        cfg = load_config(args.config)
        return args.fn(args, cfg)
    except Fail as e:
        err(str(e))
        return 1
    except KeyboardInterrupt:
        print()
        warn("stopped")
        return 130


if __name__ == "__main__":
    sys.exit(main())
