"""Step 2: narration audio + word-level timings.

Providers:
  edge      - edge-tts, free, no key, gives real WordBoundary timings (best)
  piper     - fully offline if you installed a piper voice
  espeak    - termux-tts / espeak-ng last resort
Timings fall back to a duration-weighted estimate when the engine gives none.
"""
from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
from pathlib import Path

from .util import Fail, dim, ffmpeg_bin, log, norm_word, ok, run_ff, warn


def audio_duration(path: Path) -> float:
    exe = ffmpeg_bin()
    probe = shutil.which("ffprobe")
    if probe:
        out = subprocess.run(
            [probe, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nk=1:nw=1", str(path)],
            capture_output=True, text=True,
        )
        try:
            return float(out.stdout.strip())
        except ValueError:
            pass
    # ffmpeg-only fallback: decode to null and read the reported time
    proc = subprocess.run([exe, "-hide_banner", "-nostdin", "-i", str(path),
                           "-f", "null", "-"], capture_output=True, text=True)
    best = 0.0
    for tok in proc.stderr.split():
        if tok.startswith("time="):
            t = tok[5:].strip().rstrip(",")
            try:
                h, m, s = t.split(":")
                best = max(best, int(h) * 3600 + int(m) * 60 + float(s))
            except ValueError:
                continue
    if best <= 0:
        raise Fail(f"Could not determine duration of {path.name}")
    return best


# --------------------------------------------------------------------- edge
async def _edge_render(text: str, out_mp3: Path, voice: str, rate: str, pitch: str):
    import edge_tts

    comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    marks: list[dict] = []
    wrote = False
    with open(out_mp3, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
                wrote = True
            elif chunk["type"] == "WordBoundary":
                marks.append(
                    {
                        "word": chunk["text"],
                        "start": chunk["offset"] / 1e7,
                        "end": (chunk["offset"] + chunk["duration"]) / 1e7,
                    }
                )
    if not wrote:
        raise Fail("edge-tts returned no audio")
    return marks


def _edge(text: str, out_mp3: Path, cfg: dict) -> list[dict]:
    t = cfg["tts"]
    try:
        return asyncio.run(
            _edge_render(text, out_mp3, t.get("voice", "en-US-AriaNeural"),
                         t.get("rate", "+0%"), t.get("pitch", "+0Hz"))
        )
    except ModuleNotFoundError as e:
        raise Fail("edge-tts not installed. Run:  pip install edge-tts") from e
    except Fail:
        raise
    except Exception as e:
        raise Fail(
            f"edge-tts failed ({type(e).__name__}: {e}). "
            "It needs internet. Set tts.provider to 'piper' or 'espeak' to stay offline."
        ) from e


# -------------------------------------------------------------- piper/espeak
def _piper(text: str, out_wav: Path, cfg: dict) -> list[dict]:
    exe = shutil.which("piper")
    model = cfg["tts"].get("piper_model", "")
    if not exe or not model or not Path(model).exists():
        raise Fail(
            "piper not usable. Install a piper binary + .onnx voice, then set "
            'tts.piper_model to the model path.'
        )
    proc = subprocess.run([exe, "--model", model, "--output_file", str(out_wav)],
                          input=text, text=True, capture_output=True)
    if proc.returncode != 0 or not out_wav.exists():
        raise Fail(f"piper failed: {proc.stderr[-200:]}")
    return []


def _espeak(text: str, out_wav: Path, cfg: dict) -> list[dict]:
    exe = shutil.which("espeak-ng") or shutil.which("espeak")
    if not exe:
        raise Fail("espeak-ng not found. Run:  pkg install -y espeak-ng")
    proc = subprocess.run([exe, "-w", str(out_wav), "-s", "165", text],
                          capture_output=True, text=True)
    if proc.returncode != 0 or not out_wav.exists():
        raise Fail(f"espeak failed: {proc.stderr[-200:]}")
    return []


def estimate_marks(text: str, total: float) -> list[dict]:
    """Distribute time across words weighted by length — decent when the
    engine gives no boundaries."""
    words = [w for w in text.split() if w.strip()]
    if not words:
        return []
    weights = [max(1.0, len(norm_word(w)) + 1.6) for w in words]
    tot = sum(weights)
    marks, cursor = [], 0.0
    for w, wt in zip(words, weights):
        dur = total * (wt / tot)
        marks.append({"word": w, "start": round(cursor, 3), "end": round(cursor + dur, 3)})
        cursor += dur
    return marks


def synth(cfg: dict, text: str, run_dir: Path) -> dict:
    provider = str(cfg["tts"].get("provider", "edge")).lower()
    log(f"Synthesizing narration via {provider}")
    raw = run_dir / ("voice_raw.mp3" if provider == "edge" else "voice_raw.wav")

    if provider == "edge":
        marks = _edge(text, raw, cfg)
    elif provider == "piper":
        marks = _piper(text, raw, cfg)
    elif provider in ("espeak", "espeak-ng"):
        marks = _espeak(text, raw, cfg)
    else:
        raise Fail(f"Unknown tts.provider '{provider}' (edge|piper|espeak)")

    # normalise loudness and standardise the container
    voice = run_dir / "voice.m4a"
    run_ff(["-i", str(raw), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
            "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", str(voice)])
    dur = audio_duration(voice)

    if marks:
        # rescale engine marks onto the normalised file
        span = max(m["end"] for m in marks)
        if span > 0:
            k = dur / span
            for m in marks:
                m["start"] = round(m["start"] * k, 3)
                m["end"] = round(m["end"] * k, 3)
    else:
        warn("No word timings from engine — estimating from text length.")
        marks = estimate_marks(text, dur)

    (run_dir / "marks.json").write_text(json.dumps(marks, indent=1), encoding="utf-8")
    ok(f"Narration ready — {dur:.1f}s, {len(marks)} word marks")
    dim(f"audio: {voice.name}")
    return {"audio": str(voice), "duration": dur, "marks": marks}


def scene_timings(scenes: list[str], marks: list[dict], total: float) -> list[dict]:
    """Map each sentence onto a [start, end] window using the word marks."""
    if not marks:
        per = total / max(1, len(scenes))
        return [{"text": s, "start": i * per, "end": (i + 1) * per} for i, s in enumerate(scenes)]

    idx = 0
    spans: list[dict] = []
    for si, sentence in enumerate(scenes):
        want = [norm_word(w) for w in sentence.split() if norm_word(w)]
        start_idx = idx
        matched = 0
        while idx < len(marks) and matched < len(want):
            mw = norm_word(marks[idx]["word"])
            idx += 1
            if not mw:
                continue
            if mw == want[matched] or want[matched].startswith(mw) or mw.startswith(want[matched]):
                matched += 1
            elif matched and mw == want[matched - 1]:
                continue
            else:
                matched += 1  # tolerate drift so we never stall
        start = marks[start_idx]["start"] if start_idx < len(marks) else total
        end = marks[min(idx, len(marks)) - 1]["end"] if idx else total
        if si == 0:
            start = 0.0
        spans.append({"text": sentence, "start": float(start), "end": float(end)})

    # enforce monotonic, non-degenerate spans
    for i, s in enumerate(spans):
        if i:
            s["start"] = max(s["start"], spans[i - 1]["end"])
        if s["end"] <= s["start"] + 0.35:
            s["end"] = s["start"] + 0.35
    spans[-1]["end"] = max(total, spans[-1]["start"] + 0.4)
    return spans
