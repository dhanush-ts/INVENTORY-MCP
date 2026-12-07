"""Wrap raw screenshots in a dark browser-window frame and build the README hero.

    py -3.11 docs/tools/frame.py

Reads build/gallery/raw/<name>.png (made by capture_gallery.py), writes
docs/images/screens/<name>.webp (about 1280 px wide, each under 100 KB) and
docs/images/hero.webp (collage on a dark gradient).
"""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "build/gallery/raw"
OUT = ROOT / "docs/images/screens"
HERO = ROOT / "docs/images/hero.webp"

NAMES = [
    "owner-current-products", "owner-branch-schedule", "owner-order-prediction",
    "owner-sales-prediction", "owner-machine-condition", "owner-stages-dark",
    "owner-sales-prediction-dark", "manager-shifts", "manager-stages",
    "supervisor-my-schedule", "supervisor-availability", "cashier-menu",
    "mcp-sign-in", "mcp-sign-in-dark",
]
MAX_KB = 100
SS = 2  # supersampling for smooth corners


def address_for(name: str) -> str:
    return "localhost:9000/login" if name.startswith("mcp-") else "localhost:5173"


def font(size: int):
    for f in ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def frame(shot: Image.Image, address: str, width: int = 1280, pad: int = 50) -> Image.Image:
    """Return an RGBA image `width` px wide: shadowed dark window with title bar around `shot`."""
    win_w = width - 2 * pad
    bar_h = 44
    content_h = round(shot.height * win_w / shot.width)
    win_h = bar_h + content_h
    radius = 14
    W, H = width, win_h + 2 * pad + 20
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    # soft drop shadow
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        (pad, pad + 18, pad + win_w, pad + 18 + win_h), radius, fill=(0, 0, 0, 150))
    canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(22)))

    # window (supersampled for antialiased rounded corners)
    win = Image.new("RGBA", (win_w * SS, win_h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(win)
    d.rounded_rectangle((0, 0, win_w * SS - 1, win_h * SS - 1), radius * SS, fill=(24, 28, 38, 255))
    for i, col in enumerate(((255, 95, 87), (254, 188, 46), (40, 200, 64))):
        cx, cy = (24 + i * 22) * SS, bar_h // 2 * SS
        d.ellipse((cx - 6 * SS, cy - 6 * SS, cx + 6 * SS, cy + 6 * SS), fill=col + (255,))
    pill_w, pill_h = 360, 28
    px0 = (win_w - pill_w) // 2
    py0 = (bar_h - pill_h) // 2
    d.rounded_rectangle((px0 * SS, py0 * SS, (px0 + pill_w) * SS, (py0 + pill_h) * SS),
                        pill_h // 2 * SS, fill=(40, 46, 60, 255))
    win = win.resize((win_w, win_h), Image.LANCZOS)
    d = ImageDraw.Draw(win)
    f = font(14)
    tw = d.textlength(address, font=f)
    d.text((px0 + (pill_w - tw) / 2, py0 + 5), address, font=f, fill=(190, 198, 212, 255))

    # content with rounded bottom corners
    img = shot.convert("RGB").resize((win_w, content_h), Image.LANCZOS)
    mask = Image.new("L", (win_w * SS, content_h * SS), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle((0, -radius * SS * 2, win_w * SS - 1, content_h * SS - 1), radius * SS, fill=255)
    mask = mask.resize((win_w, content_h), Image.LANCZOS)
    win.paste(img, (0, bar_h), mask)
    # thin border highlight
    canvas.alpha_composite(win, (pad, pad))
    return canvas


def save_webp(img: Image.Image, path: Path, max_kb: int, qualities=(90, 85, 80, 75, 70, 65, 60, 50)) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    for q in qualities:
        buf = io.BytesIO()
        img.save(buf, "WEBP", quality=q, method=6)
        if buf.tell() <= max_kb * 1024:
            break
    path.write_bytes(buf.getvalue())
    return buf.tell()


def build_screens() -> dict[str, Image.Image]:
    framed = {}
    for n in NAMES:
        shot = Image.open(RAW / f"{n}.png")
        im = frame(shot, address_for(n))
        framed[n] = im
        size = save_webp(im, OUT / f"{n}.webp", MAX_KB)
        print(f"{n}.webp  {size / 1024:.0f} KB")
    return framed


def build_hero(framed: dict[str, Image.Image]) -> None:
    W, H = 1800, 1100
    bg = Image.new("RGB", (W, H))
    top, bot = (11, 18, 32), (17, 24, 39)
    px = Image.new("RGB", (1, H))
    for y in range(H):
        t = y / (H - 1)
        px.putpixel((0, y), tuple(round(a + (b - a) * t) for a, b in zip(top, bot)))
    bg = px.resize((W, H))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((W // 2 - 500, H // 2 - 330, W // 2 + 500, H // 2 + 330), fill=(20, 184, 166, 55))
    bg = Image.alpha_composite(bg.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(140)))

    def place(name, width, x, y):
        im = framed[name]
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
        bg.alpha_composite(im, (x, y))

    # back to front
    place("owner-branch-schedule", 1000, 30, 60)
    place("owner-order-prediction", 1000, 770, 120)
    place("owner-sales-prediction-dark", 1100, 330, 380)
    out = bg.convert("RGB")
    size = save_webp(out, HERO, 250, qualities=(85, 80, 75, 70, 65, 60))
    print(f"hero.webp  {size / 1024:.0f} KB")


if __name__ == "__main__":
    build_hero(build_screens())
