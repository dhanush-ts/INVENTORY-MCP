"""Turn capture_dnd.py's frames into a looping, annotated animated WebP.

    py -3.11 docs/tools/make_dnd_anim.py build/dnd docs/images/drag-and-drop.webp

Annotations drawn on every frame:
  - a cursor (a hand while dragging) and a ripple where the box is grabbed,
  - a teal glow around the box being dragged,
  - an amber outline on the stage column it will land in,
  - a caption bar with a step counter explaining what is happening.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

SRC = Path(sys.argv[1] if len(sys.argv) > 1 else "build/dnd")
DST = Path(sys.argv[2] if len(sys.argv) > 2 else "docs/images/drag-and-drop.webp")
CROP = (256, 64, 1440, 900)         # main content: board, stats and toasts (sidebar/header are context-free)
OUT_W = 960
TEAL, AMBER, INK = (20, 184, 166), (245, 158, 11), (15, 23, 42)
FONT = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 26)
SMALL = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 18)
BASE_MS = 70

frames = json.loads((SRC / "frames.json").read_text())


def glow_box(img: Image.Image, box: dict, color, width: int, blur: int, pad: int = 6) -> None:
    x0, y0 = box["x"] - pad, box["y"] - pad
    x1, y1 = box["x"] + box["width"] + pad, box["y"] + box["height"] + pad
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle((x0, y0, x1, y1), radius=14, outline=color + (255,), width=width + 6)
    layer = layer.filter(ImageFilter.GaussianBlur(blur))           # soft halo
    img.alpha_composite(layer)
    ImageDraw.Draw(img).rounded_rectangle((x0, y0, x1, y1), radius=14, outline=color + (255,), width=width)


def cursor(img: Image.Image, x: float, y: float, grabbing: bool) -> None:
    d = ImageDraw.Draw(img)
    if grabbing:   # a closed hand: palm + knuckles
        d.rounded_rectangle((x - 11, y - 4, x + 13, y + 20), radius=8, fill="white", outline=INK, width=2)
        for i in range(4):
            d.ellipse((x - 11 + i * 6, y - 10, x - 3 + i * 6, y - 1), fill="white", outline=INK, width=2)
    else:          # the standard arrow
        pts = [(x, y), (x, y + 26), (x + 7, y + 19), (x + 12, y + 30), (x + 17, y + 28), (x + 12, y + 17), (x + 21, y + 17)]
        d.polygon(pts, fill="white", outline=INK)
        d.line(pts + [pts[0]], fill=INK, width=2)


def caption(img: Image.Image, text: str, step: str) -> None:
    w, h = img.size
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    tw = d.textlength(text, font=FONT)
    sw = d.textlength(step, font=SMALL) + 24
    total = sw + 14 + tw + 40
    x0, y0 = (w - total) / 2, h - 78
    d.rounded_rectangle((x0, y0, x0 + total, y0 + 54), radius=27, fill=INK + (235,))
    d.rounded_rectangle((x0 + 10, y0 + 12, x0 + 10 + sw, y0 + 42), radius=15, fill=TEAL + (255,))
    d.text((x0 + 10 + sw / 2, y0 + 27), step, font=SMALL, fill="white", anchor="mm")
    d.text((x0 + 10 + sw + 16, y0 + 27), text, font=FONT, fill="white", anchor="lm")
    img.alpha_composite(layer)


def shift(box: dict | None) -> dict | None:
    return box and {**box, "x": box["x"] - CROP[0], "y": box["y"] - CROP[1]}


steps, current, seen = [], 0, None
for f in frames:                      # number the story beats: a new drag = a new step
    if f["caption"].startswith(("Drag", "Now try")) and f["caption"] != seen:
        current += 1
    seen = f["caption"]
    steps.append(current)
total_steps = max(steps)

out, durations = [], []
for f, step in zip(frames, steps):
    img = Image.open(SRC / f["file"]).convert("RGBA").crop(CROP)
    dragging = f["target"] is not None or (f["mouse"] and f["card"] and f["caption"].startswith(("Drag", "Now try"))
                                           and f["hold"] == 1)
    if f["target"]:
        glow_box(img, shift(f["target"]), AMBER, 4, 8, pad=2)
    if f["card"] and f["mouse"] and f["caption"].startswith(("Drag", "Now try")):
        glow_box(img, shift(f["card"]), TEAL, 3, 6)
    if f["mouse"]:
        mx, my = f["mouse"][0] - CROP[0], f["mouse"][1] - CROP[1]
        if f["hold"] > 1 and f["caption"].startswith(("Drag", "Now try")):   # about to grab: ripple
            d = ImageDraw.Draw(img)
            for r, a in ((26, 90), (16, 160)):
                d.ellipse((mx - r, my - r, mx + r, my + r), outline=TEAL + (a,), width=4)
        cursor(img, mx, my, grabbing=bool(dragging))
    caption(img, f["caption"], f"{step}/{total_steps}" if step else "StockPilot")
    img = img.convert("RGB").resize((OUT_W, round(img.height * OUT_W / img.width)), Image.LANCZOS)
    out.append(img)
    durations.append(BASE_MS * f["hold"])

DST.parent.mkdir(parents=True, exist_ok=True)
out[0].save(DST, save_all=True, append_images=out[1:], duration=durations, loop=0,
            quality=55, method=6, minimize_size=True)
print(f"{DST}  {len(out)} frames, {sum(durations) / 1000:.1f}s loop, {DST.stat().st_size // 1024} KB")
# a still for the gallery: the most telling frame (mid-drag over the target column)
still = next(i for i, f in enumerate(frames) if f["target"] and f["caption"].startswith("Drag"))
out[still + 6].save(DST.with_name("drag-and-drop-still.png"))
