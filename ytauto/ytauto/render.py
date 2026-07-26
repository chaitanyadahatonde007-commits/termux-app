"""Step 4: scenes + narration + captions -> final MP4.

Strategy that survives low-RAM phones: render each scene to its own short clip
with a Ken Burns move, concat them, then mux audio and burn subtitles in one
final pass. No single giant filtergraph.
"""
from __future__ import annotations

import math
from pathlib import Path

from .util import Fail, dim, dimensions, log, ok, run_ff, warn


def _fmt_ass_time(t: float) -> str:
    t = max(0.0, t)
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h:d}:{m:02d}:{s:05.2f}"


def _ass_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")").replace("\n", " ")


def build_ass(marks: list[dict], path: Path, size: tuple[int, int], cfg: dict,
              words_per_cue: int = 3) -> Path:
    """Word-grouped captions with the active group highlighted — the
    'karaoke' look that holds retention on Shorts."""
    W, H = size
    font = cfg["render"].get("caption_font") or "DejaVu Sans"
    fsize = int(cfg["render"].get("caption_size") or 0) or max(34, int(W * 0.072))
    margin_v = int(H * (0.20 if H > W else 0.10))
    outline = max(3, int(fsize * 0.10))

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{font},{fsize},&H00FFFFFF,&H00FFFFFF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,{outline},2,2,60,60,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    groups = [marks[i:i + words_per_cue] for i in range(0, len(marks), words_per_cue)]
    for g in groups:
        if not g:
            continue
        start, end = g[0]["start"], g[-1]["end"]
        if end <= start:
            end = start + 0.28
        for i, m in enumerate(g):
            w_start = max(start, m["start"])
            w_end = min(end, max(m["end"], w_start + 0.10))
            if i == len(g) - 1:
                w_end = end
            parts = []
            for j, mm in enumerate(g):
                token = _ass_escape(mm["word"].strip())
                if not token:
                    continue
                if j == i:
                    parts.append(r"{\c&H41E4FF&\fscx108\fscy108}" + token + r"{\c&HFFFFFF&\fscx100\fscy100}")
                else:
                    parts.append(token)
            text = " ".join(parts)
            lines.append(
                f"Dialogue: 0,{_fmt_ass_time(w_start)},{_fmt_ass_time(w_end)},Cap,,0,0,0,,{text}"
            )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def render_scene_clip(image: str, out: Path, dur: float, size: tuple[int, int],
                      fps: int, idx: int) -> None:
    """Ken Burns via zoompan. Zoom direction alternates to avoid monotony."""
    W, H = size
    dur = max(0.4, float(dur))
    frames = max(2, int(round(dur * fps)))
    zoom_in = idx % 2 == 0
    # oversample then zoompan for smoother motion
    up_w, up_h = W * 2, H * 2
    if zoom_in:
        z = f"min(1.0008+0.00042*on,1.14)"
    else:
        z = f"max(1.14-0.00042*on,1.0008)"
    vf = (
        f"scale={up_w}:{up_h}:force_original_aspect_ratio=increase,"
        f"crop={up_w}:{up_h},"
        f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        f":d={frames}:s={W}x{H}:fps={fps},"
        f"format=yuv420p"
    )
    run_ff([
        "-loop", "1", "-i", str(image),
        "-t", f"{dur:.3f}", "-vf", vf,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-pix_fmt", "yuv420p", "-an", str(out),
    ])


def render(cfg: dict, run_dir: Path, images: list[str], spans: list[dict],
           audio: str, marks: list[dict], duration: float) -> str:
    size = dimensions(cfg)
    fps = int(cfg["render"].get("fps", 30))
    clips_dir = run_dir / "clips"
    clips_dir.mkdir(exist_ok=True)

    log(f"Rendering {len(spans)} scene clips at {size[0]}x{size[1]}@{fps}")
    clip_paths = []
    for i, span in enumerate(spans):
        img = images[min(i, len(images) - 1)]
        dur = max(0.5, span["end"] - span["start"])
        # pad the last scene so video >= audio
        if i == len(spans) - 1:
            dur = max(dur, duration - span["start"]) + 0.35
        cp = clips_dir / f"clip_{i:03d}.mp4"
        render_scene_clip(img, cp, dur, size, fps, i)
        clip_paths.append(cp)
        dim(f"scene {i+1}/{len(spans)}  {dur:4.1f}s")

    concat_file = run_dir / "concat.txt"
    concat_file.write_text(
        "".join(f"file '{p.as_posix()}'\n" for p in clip_paths), encoding="utf-8"
    )
    silent = run_dir / "silent.mp4"
    run_ff(["-f", "concat", "-safe", "0", "-i", str(concat_file), "-c", "copy", str(silent)])

    # audio: narration (+ optional music bed)
    music = str(cfg["render"].get("music") or "").strip()
    inputs = ["-i", str(silent), "-i", str(audio)]
    if music and Path(music).exists():
        vol = float(cfg["render"].get("music_volume", 0.10))
        inputs += ["-stream_loop", "-1", "-i", music]
        afilter = (
            f"[2:a]volume={vol},afade=t=out:st={max(0.1, duration-1.5):.2f}:d=1.5[bg];"
            f"[1:a][bg]amix=inputs=2:duration=first:dropout_transition=0[aout]"
        )
        amap = ["-filter_complex", afilter, "-map", "0:v:0", "-map", "[aout]"]
    else:
        if music:
            warn(f"music file not found: {music}")
        amap = ["-map", "0:v:0", "-map", "1:a:0"]

    args = inputs + amap
    if cfg["render"].get("captions", True) and marks:
        ass = build_ass(marks, run_dir / "captions.ass", size, cfg)
        # ffmpeg filter args need escaped separators
        esc = str(ass).replace("\\", "/").replace(":", r"\:").replace("'", r"\'")
        args += ["-vf", f"subtitles='{esc}'", "-c:v", "libx264",
                 "-preset", "veryfast", "-crf", "21"]
        dim("burning captions")
    else:
        args += ["-c:v", "copy"]

    final = run_dir / "final.mp4"
    args += ["-c:a", "aac", "-b:a", "160k", "-shortest",
             "-movflags", "+faststart", "-pix_fmt", "yuv420p", str(final)]
    log("Muxing final video")
    run_ff(args)

    mb = final.stat().st_size / 1e6
    ok(f"Video rendered — {final.name} ({mb:.1f} MB)")
    return str(final)
