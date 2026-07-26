"""Orchestrator: topic -> script -> voice -> visuals -> render -> upload."""
from __future__ import annotations

import time
import traceback
from pathlib import Path

from . import script_gen, visuals, voice
from .render import render
from .util import (Fail, dim, log, new_run_dir, ok, read_json, warn, write_json)


def make_video(cfg: dict, topic: str | None = None, do_upload: bool | None = None,
               seed: int | None = None) -> dict:
    t0 = time.time()
    if not topic:
        topic = script_gen.pick_topics(cfg, 1, seed)[0]

    run_dir = new_run_dir(topic)
    log(f"Run dir: {run_dir}")

    content = script_gen.build_content(cfg, topic, seed)
    write_json(run_dir / "content.json", content)

    v = voice.synth(cfg, content["script"], run_dir)
    spans = voice.scene_timings(content["scenes"], v["marks"], v["duration"])
    write_json(run_dir / "spans.json", spans)

    images = visuals.build_scene_images(cfg, content["scenes"], run_dir)
    thumb = visuals.build_thumbnail(cfg, content["title"], run_dir,
                                    images[0] if images else None)

    final = render(cfg, run_dir, images, spans, v["audio"], v["marks"], v["duration"])

    result = {
        "topic": topic,
        "title": content["title"],
        "description": content["description"],
        "tags": content["tags"],
        "video": final,
        "thumbnail": thumb,
        "duration": round(v["duration"], 2),
        "run_dir": str(run_dir),
        "video_id": None,
        "seconds_taken": round(time.time() - t0, 1),
    }

    should_upload = cfg["youtube"].get("enabled", False) if do_upload is None else do_upload
    if should_upload:
        from .upload import upload
        result["video_id"] = upload(cfg, final, result, thumb)
    else:
        dim("upload skipped (youtube.enabled=false)")

    write_json(run_dir / "result.json", result)
    ok(f"Done in {result['seconds_taken']}s → {final}")
    return result


def make_batch(cfg: dict, count: int, do_upload: bool | None = None,
               topics: list[str] | None = None) -> list[dict]:
    topics = topics or script_gen.pick_topics(cfg, count)
    results = []
    for i, t in enumerate(topics[:count], 1):
        print()
        log(f"===== Video {i}/{min(count, len(topics))} =====")
        try:
            results.append(make_video(cfg, t, do_upload, seed=i * 7919))
        except Fail as e:
            warn(f"Video {i} failed: {e}")
        except Exception as e:
            warn(f"Video {i} crashed: {type(e).__name__}: {e}")
            traceback.print_exc()
    return results
