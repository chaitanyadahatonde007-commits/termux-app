"""Step 3: one background image per scene + a thumbnail.

Providers:
  procedural - generated locally with Pillow (no key, no internet, always works)
  pexels     - real stock photos (needs a free API key)
"""
from __future__ import annotations

import colorsys
import hashlib
import math
import random
import re
import urllib.parse
import urllib.request
from pathlib import Path

from .util import Fail, dim, dimensions, log, ok, warn

STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "if", "then", "than", "that", "this", "these",
    "those", "is", "are", "was", "were", "be", "been", "being", "to", "of", "in", "on",
    "for", "with", "as", "at", "by", "from", "it", "its", "you", "your", "we", "our",
    "they", "them", "he", "she", "his", "her", "not", "no", "so", "up", "out", "about",
    "into", "over", "most", "more", "very", "just", "can", "will", "would", "could",
    "what", "when", "how", "why", "who", "which", "here", "there", "all", "one", "two",
}


def keywords(text: str, n: int = 3) -> list[str]:
    words = [w.lower() for w in re.findall(r"[A-Za-z]{3,}", text)]
    seen, out = set(), []
    for w in words:
        if w in STOPWORDS or w in seen:
            continue
        seen.add(w)
        out.append(w)
        if len(out) >= n:
            break
    return out or ["abstract"]


# ------------------------------------------------------------- procedural
def _palette(seed_text: str, mode: str):
    """Deep, saturated duotone. Analogous hues (not complementary) so the
    gradient stays vivid instead of turning to mud where the two ends meet."""
    h = int(hashlib.sha256(seed_text.encode()).hexdigest(), 16)
    if mode and mode != "auto":
        try:
            base = (int(mode.lstrip("#"), 16) % 360) / 360.0
        except ValueError:
            base = (h % 360) / 360.0
    else:
        base = (h % 360) / 360.0
    # keep the second hue close to the first: analogous, +25..60 degrees
    shift = (25 + ((h >> 8) % 36)) / 360.0
    second = (base + shift) % 1.0
    c1 = colorsys.hsv_to_rgb(base, 0.88, 0.30)      # deep saturated shadow
    c2 = colorsys.hsv_to_rgb(second, 0.82, 0.78)    # bright saturated light
    accent = colorsys.hsv_to_rgb((second + 0.05) % 1.0, 0.55, 1.0)
    to8 = lambda c: tuple(int(x * 255) for x in c)
    return to8(c1), to8(c2), to8(accent)


def procedural_image(text: str, path: Path, size: tuple[int, int], palette: str) -> None:
    try:
        from PIL import Image, ImageDraw, ImageFilter
    except ModuleNotFoundError as e:
        raise Fail("Pillow missing. Run:  pip install pillow") from e

    w, h = size
    c1, c2, accent = _palette(text, palette)
    rnd = random.Random(hashlib.sha256(text.encode()).hexdigest())

    # diagonal gradient base, built small then upscaled (fast on phones)
    sw, sh = 96, int(96 * h / w)
    base = Image.new("RGB", (sw, sh))
    px = base.load()
    for y in range(sh):
        for x in range(sw):
            t = (x / sw * 0.45) + (y / sh * 0.55)
            px[x, y] = (
                int(c1[0] + (c2[0] - c1[0]) * t),
                int(c1[1] + (c2[1] - c1[1]) * t),
                int(c1[2] + (c2[2] - c1[2]) * t),
            )
    img = base.resize((w, h), Image.BICUBIC)

    # soft light blobs, added with a screen blend so they brighten (never muddy)
    from PIL import ImageChops

    glow = Image.new("RGB", (w, h), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for _ in range(rnd.randint(2, 4)):
        r = rnd.randint(int(w * 0.25), int(w * 0.55))
        cx = rnd.randint(0, w)
        cy = rnd.randint(0, h)
        shade = tuple(min(255, int(v * rnd.uniform(0.22, 0.42))) for v in accent)
        gd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=shade)
    glow = glow.filter(ImageFilter.GaussianBlur(radius=int(w * 0.12)))
    img = ImageChops.screen(img, glow)

    # thin geometric lines for texture
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(rnd.randint(6, 11)):
        y0 = rnd.randint(0, h)
        d.line([(0, y0), (w, y0 + rnd.randint(-h // 5, h // 5))],
               fill=(*accent, rnd.randint(14, 34)), width=rnd.randint(1, 3))

    # gentle vignette: darkens the rim only, keeps the centre punchy
    vig = Image.new("L", (w, h), 0)
    vd = ImageDraw.Draw(vig)
    vd.ellipse([-w * 0.30, -h * 0.22, w * 1.30, h * 1.22], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(radius=int(w * 0.10)))
    dark = Image.new("RGB", (w, h), (0, 0, 0))
    img = Image.composite(img, Image.blend(img, dark, 0.40), vig)

    # bottom scrim so captions always sit on darker pixels
    scrim = Image.new("L", (w, h), 0)
    sd = ImageDraw.Draw(scrim)
    band = int(h * 0.42)
    for i in range(band):
        sd.line([(0, h - band + i), (w, h - band + i)], fill=int(255 * (i / band) ** 1.5))
    img = Image.composite(Image.blend(img, dark, 0.70), img, scrim)

    # final punch: lift saturation and contrast a touch
    from PIL import ImageEnhance

    img = ImageEnhance.Color(img).enhance(1.30)
    img = ImageEnhance.Contrast(img).enhance(1.10)

    img.save(path, "JPEG", quality=88)


# ------------------------------------------------------------------ pexels
def pexels_image(query: str, path: Path, size: tuple[int, int], key: str) -> bool:
    w, h = size
    orientation = "portrait" if h > w else ("square" if h == w else "landscape")
    url = ("https://api.pexels.com/v1/search?"
           + urllib.parse.urlencode({"query": query, "per_page": 12,
                                     "orientation": orientation}))
    try:
        req = urllib.request.Request(url, headers={"Authorization": key})
        with urllib.request.urlopen(req, timeout=45) as r:
            import json as _json
            data = _json.loads(r.read().decode())
        photos = data.get("photos") or []
        if not photos:
            return False
        pick = random.choice(photos[: min(8, len(photos))])
        src = pick["src"].get("portrait" if h > w else "large2x") or pick["src"]["large"]
        with urllib.request.urlopen(src, timeout=60) as r:
            raw = r.read()
        tmp = path.with_suffix(".dl")
        tmp.write_bytes(raw)
        from PIL import Image, ImageOps
        im = ImageOps.fit(Image.open(tmp).convert("RGB"), (w, h), Image.LANCZOS)
        im.save(path, "JPEG", quality=88)
        tmp.unlink(missing_ok=True)
        return True
    except Exception as e:
        warn(f"Pexels lookup failed for '{query}': {type(e).__name__}")
        return False


# ------------------------------------------------------------------- driver
def build_scene_images(cfg: dict, scenes: list[str], run_dir: Path) -> list[str]:
    size = dimensions(cfg)
    provider = str(cfg["visuals"].get("provider", "procedural")).lower()
    key = cfg["visuals"].get("pexels_api_key", "")
    palette = str(cfg["visuals"].get("palette", "auto"))
    if provider == "pexels" and not key:
        warn("visuals.provider=pexels but no API key — using procedural backgrounds.")
        provider = "procedural"

    log(f"Building {len(scenes)} scene visuals ({provider}, {size[0]}x{size[1]})")
    paths: list[str] = []
    for i, text in enumerate(scenes):
        p = run_dir / "scenes" / f"scene_{i:03d}.jpg"
        done = False
        if provider == "pexels":
            done = pexels_image(" ".join(keywords(text, 2)), p, size, key)
        if not done:
            procedural_image(f"{i}|{text}", p, size, palette)
        paths.append(str(p))
    ok(f"{len(paths)} scene images ready")
    return paths


def build_thumbnail(cfg: dict, title: str, run_dir: Path, base_image: str | None) -> str:
    """Thumbnail with the hook overlaid. 1280x720 as YouTube expects."""
    from PIL import Image, ImageDraw, ImageFont, ImageOps

    W, H = 1280, 720
    out = run_dir / "thumbnail.jpg"
    if base_image and Path(base_image).exists():
        img = ImageOps.fit(Image.open(base_image).convert("RGB"), (W, H), Image.LANCZOS)
    else:
        tmp = run_dir / "_thumb_bg.jpg"
        procedural_image(title, tmp, (W, H), str(cfg["visuals"].get("palette", "auto")))
        img = Image.open(tmp).convert("RGB")

    scrim = Image.new("RGB", (W, H), (0, 0, 0))
    img = Image.blend(img, scrim, 0.34)
    d = ImageDraw.Draw(img)

    font = None
    for cand in (
        "/system/fonts/Roboto-Bold.ttf",
        "/data/data/com.termux/files/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        if Path(cand).exists():
            try:
                font = ImageFont.truetype(cand, 86)
                break
            except OSError:
                continue
    if font is None:
        font = ImageFont.load_default()

    words, lines, cur = title.split(), [], ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if d.textlength(cand, font=font) > W - 130 and cur:
            lines.append(cur)
            cur = w
        else:
            cur = cand
    if cur:
        lines.append(cur)
    lines = lines[:4]

    try:
        lh = font.size + 18
    except AttributeError:
        lh = 60
    y = (H - lh * len(lines)) // 2
    for line in lines:
        x = (W - d.textlength(line, font=font)) / 2
        for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3), (-2, -2), (2, 2)):
            d.text((x + dx, y + dy), line, font=font, fill=(0, 0, 0))
        d.text((x, y), line, font=font, fill=(255, 255, 255))
        y += lh

    img.save(out, "JPEG", quality=90)
    dim(f"thumbnail: {out.name}")
    return str(out)
