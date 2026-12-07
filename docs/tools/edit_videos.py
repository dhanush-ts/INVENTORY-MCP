"""Edit the raw screen footage into the four looping README product videos.

Regenerate everything (run from the repo root, demo stack up, see capture_dnd.py):

    py -3.11 docs/tools/capture_dnd.py   build/dnd       # drag-and-drop frames + frames.json
    py -3.11 docs/tools/capture_story.py build/story     # RBAC + scheduler frames + story.json
    py -3.11 docs/tools/capture_admin_rbac.py            # role admin frames + admin_rbac.json (build/admin_rbac)

    uv venv build/.venv-video --python 3.11
    uv pip install --python build/.venv-video pillow numpy imageio imageio-ffmpeg
    build/.venv-video/Scripts/python docs/tools/edit_videos.py            # all four
    build/.venv-video/Scripts/python docs/tools/edit_videos.py rbac       # just one (dnd | rbac | schedule | roles)
    build/.venv-video/Scripts/python docs/tools/edit_videos.py rbac --no-mp4   # fast draft: 1x master, no MP4

Outputs
    docs/images/video-<name>.webp          looping animated WebP for the README (<= 2.5 MB)
    docs/images/video-<name>-poster.webp   the most telling frame (<= 120 KB)
    build/videos/video-<name>.mp4          H.264 / yuv420p, 2x resolution, for social posts
    build/videos/contact-<name>.jpg        contact sheet of 8 frames, for review

Everything shown inside the browser window is a real screenshot; this script only crops and
zooms it (an eased virtual camera) and draws overlays: glows, cursor, callouts, captions, cards.
"""

from __future__ import annotations

import json
import math
import sys
from functools import lru_cache
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
DND, STORY, ADMIN = ROOT / "build" / "dnd", ROOT / "build" / "story", ROOT / "build" / "admin_rbac"
OUT_IMG, OUT_VID = ROOT / "docs" / "images", ROOT / "build" / "videos"
FONT_DIR = Path("C:/Windows/Fonts")

DRAFT = "--no-mp4" in sys.argv           # draft: no MP4, so the master is rendered at 1x (about 4x faster)
SS = 1 if DRAFT else 2                   # master is rendered at 2x (MP4), the WebP is the 1x downscale
W, H = 1080, 820                         # WebP size
WIN_X, WIN_Y, WIN_W, BAR_H, WIN_H = 40, 60, 1000, 28, 625     # browser window; content is 1000x625 (8:5)
CAP_Y, CAP_H = 728, 74                   # caption strip, below the window
SRC_SCALE = 2                            # footage pixel density
VIEW_W, VIEW_H = 1440, 900               # footage viewport, CSS px
FPS = 30                                 # one tick = 1/30 s
WEBP_BUDGET, POSTER_BUDGET = 2_450_000, 118_000

ORANGE, TEAL, AMBER = (249, 115, 22), (20, 184, 166), (245, 158, 11)
RED, GREEN = (239, 68, 68), (34, 197, 94)
BG0, BG1, INK = (11, 18, 32), (17, 24, 39), (11, 18, 32)
WHITE, GREY, LINE = (248, 250, 252), (148, 163, 184), (40, 53, 75)
TAGLINE = "Multi-tenant restaurant inventory + workforce app, with an AI / MCP layer"


# ----------------------------------------------------------------------------- helpers

@lru_cache(maxsize=None)
def font(size: float, weight: str = "sb") -> ImageFont.FreeTypeFont:
    name = {"r": "segoeui.ttf", "sb": "seguisb.ttf", "b": "segoeuib.ttf", "m": "consolab.ttf"}[weight]
    try:
        return ImageFont.truetype(str(FONT_DIR / name), round(size * SS))
    except OSError:
        return ImageFont.load_default(round(size * SS))


@lru_cache(maxsize=6)
def load(path: Path) -> Image.Image:
    return Image.open(path).convert("RGB")


def px(v: float) -> int:
    return int(round(v * SS))


def ease(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * t * (t * (6 * t - 15) + 10)


def mix(a, b, t):
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


def cam_mix(a, b, t):
    """Camera = (x, y, w) in CSS px, height follows the 8:5 window. Zoom is interpolated geometrically."""
    t = ease(t)
    w = a[2] * (b[2] / a[2]) ** t
    cx = (a[0] + a[2] / 2) * (1 - t) + (b[0] + b[2] / 2) * t
    cy = (a[1] + a[2] * 0.3125) * (1 - t) + (b[1] + b[2] * 0.3125) * t
    h = w * 0.625
    return (min(max(cx - w / 2, 0), VIEW_W - w), min(max(cy - h / 2, 0), VIEW_H - h), w)


def box(x, y, w, h):
    return {"x": x, "y": y, "width": w, "height": h}


def comp(dst: Image.Image, src: Image.Image, x: int, y: int) -> None:
    """alpha-composite src onto dst at (x, y), clipped."""
    b = (max(0, x), max(0, y), min(dst.width, x + src.width), min(dst.height, y + src.height))
    if b[2] <= b[0] or b[3] <= b[1]:
        return
    s = src.crop((b[0] - x, b[1] - y, b[2] - x, b[3] - y))
    dst.paste(Image.alpha_composite(dst.crop(b), s), b)


def seg_width(d, segs, f):
    return sum(d.textlength(s, font=f) for s, _ in segs)


def draw_segs(d, x, y, segs, f, alpha=1.0, bg=BG1, anchor="lm"):
    for s, col in segs:
        d.text((x, y), s, font=f, fill=mix(bg, col, alpha), anchor=anchor)
        x += d.textlength(s, font=f)
    return x


def as_segs(text, default=WHITE):
    if isinstance(text, str):
        return [(text, default)]
    return [(t, default) if isinstance(t, str) else t for t in text]


# ----------------------------------------------------------------------------- overlays inside the window

class Ctx:
    """Draws overlays on a transparent layer the size of the window content; coordinates are footage CSS px."""

    def __init__(self, cam):
        self.cam = cam
        self.k = WIN_W * SS / cam[2]
        self.layer = Image.new("RGBA", (WIN_W * SS, WIN_H * SS), (0, 0, 0, 0))

    def pt(self, x, y):
        return (x - self.cam[0]) * self.k, (y - self.cam[1]) * self.k

    def glow(self, b, color, a=1.0, width=3.0, pad=5.0, radius=10.0, blur=7.0, fill_a=0.0):
        if a <= 0.01:
            return
        x0, y0 = self.pt(b["x"], b["y"])
        x1, y1 = self.pt(b["x"] + b["width"], b["y"] + b["height"])
        p, m = pad * SS, int((blur * 3 + width + 4) * SS)
        x0, y0, x1, y1 = x0 - p, y0 - p, x1 + p, y1 + p
        lw, lh = int(x1 - x0) + 2 * m, int(y1 - y0) + 2 * m
        loc = Image.new("RGBA", (lw, lh), color + (0,))
        rect, r = (m, m, lw - m, lh - m), radius * SS
        ImageDraw.Draw(loc).rounded_rectangle(rect, r, outline=color + (int(190 * a),), width=px(width + 5))
        loc = loc.filter(ImageFilter.GaussianBlur(blur * SS))
        ImageDraw.Draw(loc).rounded_rectangle(rect, r, outline=color + (int(255 * a),), width=px(width),
                                              fill=color + (int(255 * fill_a),) if fill_a else None)
        comp(self.layer, loc, int(x0) - m, int(y0) - m)

    def ripple(self, x, y, t, color=TEAL):
        cx, cy = self.pt(x, y)
        d = ImageDraw.Draw(self.layer)
        for off, base in ((0.0, 255), (0.35, 150)):
            tt = t - off
            if 0 <= tt <= 1:
                r = (10 + 34 * tt) * SS
                d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color + (int(base * (1 - tt)),), width=px(3.5))

    def cursor(self, x, y, grab=False):
        cx, cy = self.pt(x, y)
        s = (1.15 if grab else 1.45) * SS
        shadow = Image.new("RGBA", (int(60 * s), int(60 * s)), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shadow)
        ox, oy = 15 * s, 14 * s
        if grab:
            def hand(d, dx, dy, fill, outline):
                d.rounded_rectangle((ox - 11 * s + dx, oy - 3 * s + dy, ox + 13 * s + dx, oy + 19 * s + dy),
                                    radius=7 * s, fill=fill, outline=outline, width=px(1.6))
                for i in range(4):
                    d.rounded_rectangle((ox - 11 * s + i * 6 * s + dx, oy - 10 * s + dy,
                                         ox - 4.4 * s + i * 6 * s + dx, oy + 3 * s + dy),
                                        radius=3 * s, fill=fill, outline=outline, width=px(1.6))
                d.rectangle((ox - 9 * s + dx, oy - 1 * s + dy, ox + 11 * s + dx, oy + 6 * s + dy), fill=fill)
            hand(sd, 2 * s, 3 * s, (0, 0, 0, 110), None)
            shadow = shadow.filter(ImageFilter.GaussianBlur(2.5 * SS))
            hand(ImageDraw.Draw(shadow), 0, 0, (255, 255, 255, 255), INK + (255,))
        else:
            pts = [(0, 0), (0, 26), (7, 19), (12, 30), (17, 28), (12, 17), (21, 17)]
            def arrow(d, dx, dy, fill, outline):
                d.polygon([(ox + px_ * s + dx, oy + py_ * s + dy) for px_, py_ in pts], fill=fill,
                          outline=outline, width=px(1.7))
            arrow(sd, 2 * s, 3 * s, (0, 0, 0, 120), None)
            shadow = shadow.filter(ImageFilter.GaussianBlur(2.5 * SS))
            arrow(ImageDraw.Draw(shadow), 0, 0, (255, 255, 255, 255), INK + (255,))
        comp(self.layer, shadow, int(cx - ox - (14 * s if grab else 0)), int(cy - oy))   # the hand sits left of the handle

    def tag(self, text, x, y, color, fg=INK, anchor="lm", size=15.0, dx=0.0, dy=0.0, a=1.0, weight="b"):
        """A pill label anchored at a footage point (+ an offset in output px)."""
        if a <= 0.01:
            return
        f = font(size, weight)
        segs = as_segs(text, fg)
        d = ImageDraw.Draw(self.layer)
        tw = seg_width(d, segs, f)
        padx, hh = 11 * SS, (size * 0.5 + 8) * SS
        cx, cy = self.pt(x, y)
        cx, cy = cx + dx * SS, cy + dy * SS
        w = tw + 2 * padx
        left = {"l": cx, "m": cx - w / 2, "r": cx - w}[anchor[0]]
        top = {"m": cy - hh, "b": cy - 2 * hh, "t": cy}[anchor[1]]
        loc = Image.new("RGBA", (int(w) + 2, int(2 * hh) + 2), (0, 0, 0, 0))
        ld = ImageDraw.Draw(loc)
        ld.rounded_rectangle((0, 0, w, 2 * hh), radius=hh, fill=color + (int(245 * a),))
        xx = padx
        for s_, col in segs:
            ld.text((xx, hh), s_, font=f, fill=col + (int(255 * a),), anchor="lm")
            xx += ld.textlength(s_, font=f)
        comp(self.layer, loc, int(left), int(top))

    def callout(self, text, x, y, border=RED, a=1.0, size=19.0, dy=0.0):
        """A dark speech bubble whose pointer tip touches footage point (x, y) from above."""
        if a <= 0.01:
            return
        f = font(size, "sb")
        segs = as_segs(text)
        d = ImageDraw.Draw(self.layer)
        tw = seg_width(d, segs, f)
        padx, hh, tip = 18 * SS, 23 * SS, 12 * SS
        w = tw + 2 * padx
        cx, cy = self.pt(x, y)
        cy += dy * SS
        loc = Image.new("RGBA", (int(w) + 4, int(2 * hh + tip) + 4), (0, 0, 0, 0))
        ld = ImageDraw.Draw(loc)
        fill, line = BG0 + (int(242 * a),), border + (int(255 * a),)
        ld.polygon([(w / 2 - tip, 2 * hh - 2), (w / 2 + tip, 2 * hh - 2), (w / 2, 2 * hh + tip)], fill=line)
        ld.rounded_rectangle((1, 1, w, 2 * hh), radius=14 * SS, fill=fill, outline=line, width=px(2))
        ld.polygon([(w / 2 - tip + 3 * SS, 2 * hh - px(2.5)), (w / 2 + tip - 3 * SS, 2 * hh - px(2.5)),
                    (w / 2, 2 * hh + tip - 4 * SS)], fill=fill)
        xx = padx
        for s_, col in segs:
            ld.text((xx, hh), s_, font=f, fill=col + (int(255 * a),), anchor="lm")
            xx += ld.textlength(s_, font=f)
        comp(self.layer, loc, int(cx - w / 2), int(cy - 2 * hh - tip))


# ----------------------------------------------------------------------------- the presentation frame

class Stage:
    def __init__(self, title: str, accent, tag: str | None = None):
        self.accent = accent
        self.base = self._base(title, tag)
        self.mask = Image.new("L", (WIN_W * SS, WIN_H * SS), 0)
        ImageDraw.Draw(self.mask).rounded_rectangle((0, 0, WIN_W * SS - 1, WIN_H * SS - 1), radius=12 * SS,
                                                    fill=255, corners=(False, False, True, True))

    def _base(self, title, tag):
        import numpy as np
        mw, mh = W * SS, H * SS
        yy, xx = np.mgrid[0:mh, 0:mw].astype("float32")
        t = (yy / mh * 0.75 + xx / mw * 0.25)[..., None]
        img = np.array(BG0, "float32") * (1 - t) + np.array(BG1, "float32") * t
        for (gx, gy, rad, col, amt) in ((0.12, 0.0, 0.55, self.accent, 0.16), (0.95, 1.0, 0.5, ORANGE, 0.07)):
            g = np.exp(-(((xx / mw - gx) ** 2 + ((yy / mh - gy) * mh / mw) ** 2) / (rad * rad)) * 3.0)[..., None]
            img += np.array(col, "float32") * g * amt
        img += np.random.default_rng(7).uniform(-0.5, 0.5, img.shape)          # dither against banding
        im = Image.fromarray(img.clip(0, 255).astype("uint8"), "RGB").convert("RGBA")
        # window shadow
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        x0, y0, x1, y1 = px(WIN_X), px(WIN_Y), px(WIN_X + WIN_W), px(WIN_Y + BAR_H + WIN_H)
        ImageDraw.Draw(sh).rounded_rectangle((x0, y0 + px(10), x1, y1 + px(14)), radius=px(14), fill=(0, 0, 0, 170))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(px(16))))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((x0 - px(1), y0 - px(1), x1 + px(1) - 1, y1 + px(1) - 1), radius=px(13), fill=(51, 65, 85))
        d.rounded_rectangle((x0, y0, x1 - 1, y1 - 1), radius=px(12), fill=(30, 41, 59))
        for i, c in enumerate(((248, 113, 113), (251, 191, 36), (74, 222, 128))):
            cx, cy = px(WIN_X + 18 + i * 17), px(WIN_Y + BAR_H / 2)
            d.ellipse((cx - px(5), cy - px(5), cx + px(5), cy + px(5)), fill=c)
        pw = 250
        d.rounded_rectangle((px(WIN_X + WIN_W / 2 - pw / 2), px(WIN_Y + 5), px(WIN_X + WIN_W / 2 + pw / 2),
                             px(WIN_Y + BAR_H - 5)), radius=px(9), fill=(15, 23, 42))
        d.text((px(WIN_X + WIN_W / 2), px(WIN_Y + BAR_H / 2 - 0.5)), "StockPilot", font=font(11.5, "sb"),
               fill=(148, 163, 184), anchor="mm")
        # title row on the canvas
        d.rounded_rectangle((px(WIN_X), px(19), px(WIN_X + 22), px(41)), radius=px(6), fill=ORANGE)
        d.rounded_rectangle((px(WIN_X + 6.5), px(25.5), px(WIN_X + 15.5), px(34.5)), radius=px(2.5), fill=(255, 237, 213))
        x = px(WIN_X + 32)
        d.text((x, px(30)), "StockPilot", font=font(17, "b"), fill=WHITE, anchor="lm")
        x += d.textlength("StockPilot", font=font(17, "b")) + px(12)
        d.text((x, px(30)), "/", font=font(17, "r"), fill=(71, 85, 105), anchor="lm")
        x += d.textlength("/", font=font(17, "r")) + px(12)
        d.text((x, px(30.5)), title, font=font(16.5, "sb"), fill=(203, 213, 225), anchor="lm")
        if tag:
            f = font(13, "sb")
            tw = d.textlength(tag, font=f)
            xr = px(WIN_X + WIN_W)
            d.rounded_rectangle((xr - tw - px(26), px(17), xr, px(43)), radius=px(13),
                                fill=mix(BG0, self.accent, 0.16), outline=mix(BG0, self.accent, 0.75), width=px(1.2))
            d.text((xr - px(13), px(30)), tag, font=f, fill=mix(self.accent, WHITE, 0.55), anchor="rm")
        # caption strip
        d.rounded_rectangle((px(WIN_X), px(CAP_Y), px(WIN_X + WIN_W), px(CAP_Y + CAP_H)), radius=px(16),
                            fill=BG1, outline=LINE, width=px(1.2))
        return im.convert("RGB")

    def view(self, src, cam):
        def one(im):
            x, y, w = cam
            b = (x * SRC_SCALE, y * SRC_SCALE, (x + w) * SRC_SCALE, (y + w * 0.625) * SRC_SCALE)
            return im.resize((WIN_W * SS, WIN_H * SS), Image.LANCZOS, box=b)
        if isinstance(src, tuple):
            a, b_, t = src
            if t <= 0:
                return one(a)
            if t >= 1:
                return one(b_)
            return Image.blend(one(a), one(b_), t)
        return one(src)

    def frame(self, src, cam, draw=None, cap=None, dim=0.0, card=None, top=None) -> Image.Image:
        content = self.view(src, cam)
        if draw:
            ctx = Ctx(cam)
            draw(ctx)
            content = Image.alpha_composite(content.convert("RGBA"), ctx.layer).convert("RGB")
        if dim > 0:
            content = content.filter(ImageFilter.GaussianBlur(9 * SS * dim))
            content = Image.blend(content, Image.new("RGB", content.size, BG0), 0.86 * dim)
            if card:
                content = self._card(content, card, dim)
        im = self.base.copy()
        im.paste(content, (px(WIN_X), px(WIN_Y + BAR_H)), self.mask)
        d = ImageDraw.Draw(im)
        if top:
            top(d)
        if cap:
            self._caption(im, d, cap)
        return im

    def _card(self, content, card, a):
        layer = Image.new("RGBA", content.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        cw, ch = content.size
        rows = []                                               # (height, drawer)
        if card.get("kicker"):
            rows.append((30, lambda y: d.text((cw / 2, y), card["kicker"], font=font(15, "b"),
                                              fill=self.accent + (255,), anchor="mm")))
            rows.append((12, None))
        for line in card.get("title", []):
            size = card.get("size", 44)
            rows.append((size * 1.28, lambda y, line=line, size=size: d.text(
                (cw / 2, y), line, font=font(size, card.get("weight", "b")), fill=WHITE + (255,), anchor="mm")))
        if card.get("sub"):
            rows.append((14, None))
            rows.append((30, lambda y: d.text((cw / 2, y), card["sub"], font=font(20, "r"),
                                              fill=(203, 213, 225, 255), anchor="mm")))
        if card.get("chips"):
            f = font(19, "sb")
            widths = [d.textlength(c, font=f) + px(36) for c in card["chips"]]
            gap = px(14)
            total = sum(widths) + gap * (len(widths) - 1)

            def chips(y):
                x = cw / 2 - total / 2
                for c, w_ in zip(card["chips"], widths):
                    d.rounded_rectangle((x, y - px(21), x + w_, y + px(21)), radius=px(21),
                                        fill=mix(BG0, self.accent, 0.22) + (255,),
                                        outline=self.accent + (255,), width=px(1.6))
                    d.text((x + w_ / 2, y - px(1)), c, font=f, fill=WHITE + (255,), anchor="mm")
                    x += w_ + gap
            rows.append((26, None))
            rows.append((46, chips))
        total_h = sum(h for h, _ in rows) * SS
        y = ch / 2 - total_h / 2
        for h, fn in rows:
            if fn:
                fn(y + h * SS / 2)
            y += h * SS
        ux = px(54)                                             # accent rule under the block
        d.rounded_rectangle((cw / 2 - ux, y + px(20), cw / 2 + ux, y + px(24)), radius=px(2), fill=self.accent + (255,))
        if a < 1:
            layer.putalpha(layer.getchannel("A").point(lambda v: int(v * a)))
        return Image.alpha_composite(content.convert("RGBA"), layer).convert("RGB")

    def _caption(self, im, d, cap):
        a = cap.get("alpha", 1.0)
        x, yc = px(WIN_X + 16), px(CAP_Y + CAP_H / 2)
        right = px(WIN_X + WIN_W - 18)
        if cap.get("counter"):
            right = self._counter(im, d, cap["counter"], right, yc)
        step = cap.get("step")
        if step:
            f = font(16, "b")
            col = cap.get("chip", self.accent)
            w_ = d.textlength(step, font=f) + px(26)
            d.rounded_rectangle((x, yc - px(18), x + w_, yc + px(18)), radius=px(18), fill=mix(BG1, col, a))
            d.text((x + w_ / 2, yc - px(1)), step, font=f, fill=mix(col, INK, a), anchor="mm")
            x += w_ + px(16)
        segs, sub = as_segs(cap["text"]), cap.get("sub")
        size = 23.0
        while seg_width(d, segs, font(size, "sb")) > right - x and size > 14:
            size -= 0.5
        draw_segs(d, x, yc - (px(13) if sub else px(1)), segs, font(size, "sb"), a)
        if sub:
            size = 16.5
            ssegs = as_segs(sub, GREY)
            while seg_width(d, ssegs, font(size, "r")) > right - x and size > 11:
                size -= 0.5
            draw_segs(d, x, yc + px(16), ssegs, font(size, "r"), a)

    def _counter(self, im, d, c, right, yc):
        """'AI tools 26 -> 27 + list_menu' widget at the right end of the caption strip.

        Optional keys: label, color, hi (colour of the new number), chip_w (widest chip text, to keep the width fixed).
        """
        fn, fl, fm = font(31, "b"), font(13, "b"), font(15, "m")
        label, col = c.get("label", "AI TOOLS"), c.get("color", TEAL)
        chip_w = d.textlength(c["chip"], font=fm) + px(22)
        room = max(chip_w, d.textlength(c.get("chip_w", ""), font=fm) + px(22))
        num_w = d.textlength("88", font=fn)
        x1 = right
        x0 = x1 - room - px(12) - num_w - px(12) - d.textlength(label, font=fl) - px(30)
        d.rounded_rectangle((x0, yc - px(25), x1, yc + px(25)), radius=px(12), fill=mix(BG1, col, 0.10),
                            outline=mix(BG1, col, 0.35 + 0.65 * c.get("flash", 0)), width=px(1.5))
        x = x0 + px(14)
        d.text((x, yc), label, font=fl, fill=mix(BG1, col, 0.85), anchor="lm")
        x += d.textlength(label, font=fl) + px(12)
        t = ease(c.get("t", 0))
        num = Image.new("RGBA", (int(num_w) + 4, px(44)), (0, 0, 0, 0))
        nd = ImageDraw.Draw(num)
        hh = px(22)
        if t < 1:
            nd.text((num.width / 2, hh - t * px(34)), str(c["a"]), font=fn, fill=WHITE + (int(255 * (1 - t)),), anchor="mm")
        if t > 0:
            nd.text((num.width / 2, hh + (1 - t) * px(34)), str(c["b"]), font=fn,
                    fill=c.get("hi", (94, 234, 212)) + (int(255 * t),), anchor="mm")
        comp_rgb(im, num, int(x), int(yc - hh - px(2)))
        x += num_w + px(12)
        ca = c.get("chip_a", 0)
        if ca > 0:
            d2 = ImageDraw.Draw(im)
            bgc = mix(BG1, col, 0.10)
            d2.rounded_rectangle((x, yc - px(15), x + chip_w, yc + px(15)), radius=px(8), fill=mix(bgc, col, ca))
            d2.text((x + chip_w / 2, yc), c["chip"], font=fm, fill=mix(col, INK, ca), anchor="mm")
        return x0 - px(16)


def comp_rgb(dst: Image.Image, src: Image.Image, x: int, y: int) -> None:
    region = dst.crop((x, y, x + src.width, y + src.height)).convert("RGBA")
    dst.paste(Image.alpha_composite(region, src).convert("RGB"), (x, y))


# ----------------------------------------------------------------------------- output

class Sink:
    """Collects (master frame, ticks); streams the MP4, keeps deduplicated 1x frames for the WebP."""

    def __init__(self, name: str, mp4: bool = True):
        self.name, self.frames, self.ticks, self.poster, self.last = name, [], [], None, None
        self.mp4 = None
        if mp4:
            OUT_VID.mkdir(parents=True, exist_ok=True)
            self.mp4 = imageio_ffmpeg.write_frames(
                str(OUT_VID / f"video-{name}.mp4"), (W * SS, H * SS), fps=FPS, codec="libx264",
                pix_fmt_in="rgb24", pix_fmt_out="yuv420p", quality=None, macro_block_size=2,
                output_params=["-crf", "17", "-preset", "slow", "-movflags", "+faststart"])
            self.mp4.send(None)

    def __call__(self, img: Image.Image, ticks: int = 2, poster: bool = False) -> Image.Image:
        if self.mp4:
            raw = img.tobytes()
            for _ in range(ticks):
                self.mp4.send(raw)
        small = img if img.size == (W, H) else img.resize((W, H), Image.LANCZOS)
        if poster:
            self.poster = small
        raw = small.tobytes()
        if raw == self.last:
            self.ticks[-1] += ticks
        else:
            self.frames.append(small)
            self.ticks.append(ticks)
            self.last = raw
        return img

    def loop_to(self, first: Image.Image, last: Image.Image, steps: int = 4) -> None:
        for i in range(1, steps + 1):
            self(Image.blend(last, first, ease(i / (steps + 1))), 2)

    def finish(self) -> dict:
        if self.mp4:
            self.mp4.close()
        OUT_IMG.mkdir(parents=True, exist_ok=True)
        ends = [round(t * 1000 / FPS) for t in _cumsum(self.ticks)]
        durs = [b - a for a, b in zip([0] + ends[:-1], ends)]
        dst = OUT_IMG / f"video-{self.name}.webp"
        plan = plan_frames(self.frames)
        lo, hi, q = 30, 84, None                                # highest quality that fits the budget
        while lo <= hi:
            mid = (lo + hi) // 2
            data = build_webp(plan, durs, mid)
            if len(data) <= WEBP_BUDGET:
                q, best, lo = mid, data, mid + 1
            else:
                hi = mid - 1
        if q is None:
            q, best = 30, build_webp(plan, durs, 30)
        dst.write_bytes(best)
        poster = self.poster or self.frames[len(self.frames) // 2]
        pdst = OUT_IMG / f"video-{self.name}-poster.webp"
        for pq in (88, 82, 76, 70, 62, 54, 46, 38):
            poster.save(pdst, quality=pq, method=6)
            if pdst.stat().st_size <= POSTER_BUDGET:
                break
        self._sheet(durs)
        with Image.open(dst) as im:                             # verify what was written, by decoding it
            import numpy as np
            ms, worst = 0, 0.0
            for i in range(im.n_frames):
                im.seek(i)
                im.load()
                ms += im.info["duration"]
                err = np.abs(np.asarray(im.convert("RGB"), "int16") - np.asarray(self.frames[i], "int16"))
                worst = max(worst, float(err.mean()))
            info = {"file": dst.name, "kb": dst.stat().st_size // 1024, "frames": im.n_frames, "size": im.size,
                    "loop": im.info.get("loop"), "seconds": round(ms / 1000, 2), "quality": q,
                    "worst_frame_error": round(worst, 2),
                    "poster_kb": pdst.stat().st_size // 1024, "poster_q": pq}
        if self.mp4:
            info["mp4_kb"] = (OUT_VID / f"video-{self.name}.mp4").stat().st_size // 1024
        print(info, flush=True)
        return info

    def _sheet(self, durs, n=8):
        total, ends, picks = sum(durs), _cumsum(durs), []
        for i in range(n):
            t = (i + 0.5) / n * total
            picks.append(next(j for j, e in enumerate(ends) if e >= t))
        sheet = Image.new("RGB", (W * 2 + 30, (H + 10) * (n // 2) + 10), (30, 30, 30))
        for i, j in enumerate(picks):
            sheet.paste(self.frames[j], (10 + (i % 2) * (W + 10), 10 + (i // 2) * (H + 10)))
        OUT_VID.mkdir(parents=True, exist_ok=True)
        sheet.save(OUT_VID / f"contact-{self.name}.jpg", quality=88)


# The animated WebP is assembled here instead of by libwebp's animation encoder. That encoder skips
# blocks that are "similar enough" to the previous frame, so slow fades (glows, captions) leave ghost
# residue behind. Here a block is re-sent whenever it changed at all, so every frame decodes clean.

BLOCK = 16


def plan_frames(frames):
    """Per frame: (x, y, RGB or RGBA crop). Unchanged 16 px blocks inside the crop are transparent."""
    import numpy as np

    def dilate(m):
        q = np.pad(m, 1)
        return (q[1:-1, 1:-1] | q[:-2, 1:-1] | q[2:, 1:-1] | q[1:-1, :-2] | q[1:-1, 2:]
                | q[:-2, :-2] | q[:-2, 2:] | q[2:, :-2] | q[2:, 2:])

    hb, wb = -(-H // BLOCK), -(-W // BLOCK)
    grow = lambda m: np.kron(m, np.ones((BLOCK, BLOCK), bool))[:H, :W]
    plan, prev = [(0, 0, frames[0])], np.asarray(frames[0])
    for im in frames[1:]:
        cur = np.asarray(im)
        pad = np.zeros((hb * BLOCK, wb * BLOCK), bool)
        pad[:H, :W] = (cur != prev).any(axis=2)
        # changed blocks, plus their neighbours: those hold the lossy fringe of what used to be next to them
        send = dilate(pad.reshape(hb, BLOCK, wb, BLOCK).any(axis=(1, 3)))
        ys, xs = np.nonzero(send.any(axis=1))[0], np.nonzero(send.any(axis=0))[0]
        x0, y0, x1, y1 = xs[0] * BLOCK, ys[0] * BLOCK, min(W, (xs[-1] + 1) * BLOCK), min(H, (ys[-1] + 1) * BLOCK)
        if send[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1].mean() < 0.9:
            rgb = cur.copy()                                    # real pixels one block further out keep the block
            rgb[~grow(dilate(send))] = cur[y0:y1, x0:x1].reshape(-1, 3).mean(axis=0)   # edges clean; the rest is flat
            crop = Image.fromarray(rgb, "RGB").crop((x0, y0, x1, y1))
            crop.putalpha(Image.fromarray((grow(send) * 255).astype("uint8"), "L").crop((x0, y0, x1, y1)))
        else:
            crop = im.crop((x0, y0, x1, y1))
        plan.append((x0, y0, crop))
        prev = cur
    return plan


def _chunks(data: bytes):
    pos = 12
    while pos < len(data):
        tag, size = data[pos:pos + 4], int.from_bytes(data[pos + 4:pos + 8], "little")
        yield tag, data[pos + 8:pos + 8 + size]
        pos += 8 + size + (size & 1)


def _chunk(tag: bytes, payload: bytes) -> bytes:
    return tag + len(payload).to_bytes(4, "little") + payload + (b"\0" if len(payload) & 1 else b"")


def build_webp(plan, durs, quality) -> bytes:
    import io
    from concurrent.futures import ThreadPoolExecutor

    def one(item):
        buf = io.BytesIO()
        item[2].save(buf, "WEBP", quality=quality, method=5, exact=True)
        return b"".join(_chunk(t, d) for t, d in _chunks(buf.getvalue()) if t in (b"ALPH", b"VP8 ", b"VP8L"))

    u24 = lambda v: int(v).to_bytes(3, "little")
    with ThreadPoolExecutor() as pool:
        coded = list(pool.map(one, plan))
    body = _chunk(b"VP8X", bytes([0x12, 0, 0, 0]) + u24(W - 1) + u24(H - 1))          # animation + alpha
    body += _chunk(b"ANIM", bytes(4) + (0).to_bytes(2, "little"))                     # loop forever
    for (x, y, im), dur, data in zip(plan, durs, coded):
        blend = 0 if im.mode == "RGBA" else 2                                         # 2 = overwrite, no blending
        body += _chunk(b"ANMF", u24(x // 2) + u24(y // 2) + u24(im.width - 1) + u24(im.height - 1) + u24(dur)
                       + bytes([blend]) + data)
    return b"RIFF" + (len(body) + 4).to_bytes(4, "little") + b"WEBP" + body


def _cumsum(v):
    out, s = [], 0
    for x in v:
        s += x
        out.append(s)
    return out


def brand_cap(alpha=1.0):
    return {"step": "StockPilot", "chip": ORANGE, "text": [(TAGLINE, (203, 213, 225))], "alpha": alpha}


def intro(st, emit, src, cam, card, hold=34, top=None):
    """Title card over the blurred first shot, then it clears. Returns the very first frame (for the loop)."""
    first = emit(st.frame(src, cam, dim=1, card=card, cap=brand_cap(), top=top), hold)
    for i in range(1, 6):
        emit(st.frame(src, cam, dim=1 - ease(i / 6), card=card, cap=brand_cap(1 - i / 6), top=top), 2)
    return first


def outro(st, emit, src, cam, card, first, hold=40, draw=None, top=None):
    for i in range(1, 6):
        emit(st.frame(src, cam, draw=draw, dim=ease(i / 6), card=card, cap=brand_cap(i / 6), top=top), 2)
    last = emit(st.frame(src, cam, draw=draw, dim=1, card=card, cap=brand_cap(), top=top), hold)
    emit.loop_to(first, last)


def move(st, emit, src, cam_a, cam_b, n, draw=None, cap=None, top=None, ticks=2):
    for i in range(1, n + 1):
        emit(st.frame(src, cam_mix(cam_a, cam_b, i / n), draw=draw, cap=cap, top=top), ticks)


def pulse(i, n):
    """0..1..0 over n frames."""
    return math.sin(math.pi * (i + 1) / (n + 1))


# ----------------------------------------------------------------------------- 1. drag and drop

def video_dnd(mp4=True):
    frames = json.loads((DND / "frames.json").read_text())
    img = lambda i: load(DND / frames[i]["file"])
    st = Stage("Drag-and-drop stock stages", TEAL, "FIFO · enforced by the API")
    emit = Sink("drag-and-drop", mp4)
    FULL, BOARD, LAND, TOAST = (0, 0, 1440), (280, 180, 1152), (560, 350, 880), (800, 500, 640)
    toast, older = box(1036, 810, 388, 74), box(568, 485, 263, 92)

    first = intro(st, emit, img(0), FULL, {
        "kicker": "INVENTORY  ·  STAGES BOARD", "title": ["Drag stock between stages,", "FIFO enforced by the API"]}, hold=26)

    cap = {"step": "Board", "text": "Stock boxes live on a board: one column per stage"}
    move(st, emit, img(0), FULL, BOARD, 9, cap=cap)
    emit(st.frame(img(0), BOARD, cap=cap), 6)
    cursor_at = [640.0, 700.0]

    def drag(a, b, cap, ticks=2, travel=6):
        """Frames a..b of the footage: cursor travels to the grab point, grabs, drags to the drop."""
        f = frames[a]
        mx, my = f["mouse"]
        for i in range(1, travel + 1):
            t = ease(i / travel)
            x, y = cursor_at[0] + (mx - cursor_at[0]) * t, cursor_at[1] + (my - cursor_at[1]) * t
            emit(st.frame(img(a), BOARD, cap=cap, draw=lambda c: (
                c.glow(f["card"], TEAL, a=t * 0.8), c.cursor(x, y))), 2)
        for i in range(4):
            emit(st.frame(img(a), BOARD, cap=cap, draw=lambda c: (
                c.glow(f["card"], TEAL), c.ripple(mx, my, i / 4), c.cursor(mx, my, grab=i > 0))), 2)
        for j in range(a + 1, b + 1):
            g = frames[j]
            emit(st.frame(img(j), BOARD, cap=cap, draw=lambda c: (
                g["target"] and c.glow(g["target"], TEAL, a=0.55, width=2.5, pad=1, radius=12, blur=9),
                c.glow(g["card"], TEAL, width=3.5, blur=9), c.cursor(*g["mouse"], grab=True))), ticks)
        cursor_at[:] = frames[b]["mouse"]

    # beat 1: Beef, Freezer -> Kitchen: saved
    drag(1, 23, {"step": "1/3", "text": "Drag the Beef box from Freezer to Kitchen"})
    cap = {"step": "1/3", "text": [("Saved. ", (74, 222, 128)), "One PATCH: the API checks the role and the tenant"]}
    for n, j in enumerate(range(24, 33)):
        g = frames[j]
        emit(st.frame(img(j), cam_mix(BOARD, LAND, (n + 1) / 9), cap=cap, draw=lambda c: (
            c.glow(g["card"], TEAL, a=1 - n / 14), c.cursor(*g["mouse"]))), 2)
    g = frames[33]
    for i in range(8):
        emit(st.frame(img(33), LAND, cap=cap, draw=lambda c: (
            c.glow(g["card"], TEAL, a=0.45), c.glow(toast, GREEN, a=pulse(i, 8), pad=7 + 5 * i / 8, radius=12),
            c.cursor(*g["mouse"]))), 2, poster=False)
    emit(st.frame(img(33), LAND, cap=cap, draw=lambda c: (c.glow(g["card"], TEAL, a=0.45), c.cursor(*g["mouse"]))), 8)
    move(st, emit, img(33), LAND, BOARD, 8, cap=cap, draw=lambda c: c.cursor(*g["mouse"]))

    # beat 2: the newer Pepper box: refused
    drag(34, 56, {"step": "2/3", "text": [("Now try the ", WHITE), ("newer", (94, 234, 212)), (" Pepper box…", WHITE)]})
    cap = {"step": "2/3", "chip": RED,
           "text": [("Refused. ", (252, 129, 129)), "FIFO: the older Pepper box must move first"]}
    for j in (57, 58, 59):
        g = frames[j]
        emit(st.frame(img(j), BOARD, cap=cap, draw=lambda c: (c.glow(g["card"], RED, width=3.5, blur=9),
                                                              c.cursor(*g["mouse"]))), 3)
    g = frames[66]
    def refused(c, i=0, n=1, k=1.0):
        c.glow(g["card"], RED, a=0.75 * k, width=3)
        c.tag("newer box: snapped back", g["card"]["x"] + 5, g["card"]["y"] + g["card"]["height"] - 4, RED, fg=WHITE,
              anchor="lb", size=13, a=k)
        c.glow(older, AMBER, a=(0.6 + 0.4 * pulse(i, n)) * k, width=3)
        c.tag("older box: goes first", older["x"] + 5, older["y"] + older["height"] - 4, AMBER, anchor="lb", size=13, a=k)
        c.cursor(*g["mouse"])
    for i in range(8):
        emit(st.frame(img(66), BOARD, cap=cap, draw=lambda c: refused(c, i, 8)), 2)
    for i in range(1, 10):
        emit(st.frame(img(66), cam_mix(BOARD, TOAST, i / 9), cap=cap, draw=lambda c: refused(c, k=1 - i / 9)), 2)
    say = [("API refuses: ", (252, 129, 129)), "older Pepper box must go first"]
    for i in range(8):
        emit(st.frame(img(66), TOAST, cap=cap, draw=lambda c: (
            c.glow(toast, RED, a=pulse(i, 8), pad=6 + 5 * i / 8, radius=12),
            c.callout(say, 1230, 800, a=min(1, (i + 1) / 4), dy=-6 * min(1, (i + 1) / 4) + 2))), 2)
    emit(st.frame(img(66), TOAST, cap=cap, draw=lambda c: c.callout(say, 1230, 800, dy=-4)), 28, poster=True)
    move(st, emit, img(66), TOAST, BOARD, 8, cap=cap, draw=lambda c: c.cursor(*g["mouse"]))

    # beat 3: Beef back: the loop closes
    cap = {"step": "3/3", "text": "Drag Beef back to Freezer: the board is as it started"}
    drag(67, 89, cap, ticks=1)
    for j in range(90, 99):
        g = frames[j]
        emit(st.frame(img(j), BOARD, cap=cap, draw=lambda c: (c.glow(g["card"], TEAL, a=1 - (j - 90) / 12),
                                                              c.cursor(*g["mouse"]))), 1)
    g = frames[99]
    for i in range(6):
        emit(st.frame(img(99), BOARD, cap=cap, draw=lambda c: (
            c.glow(toast, GREEN, a=pulse(i, 6), pad=7 + 5 * i / 6, radius=12), c.cursor(*g["mouse"]))), 2)
    emit(st.frame(img(99), BOARD, cap=cap, draw=lambda c: c.cursor(*g["mouse"])), 8)
    outro(st, emit, img(99), BOARD, {"kicker": "EVERY MOVE", "title": ["= 1 PATCH to the API"],
                                     "chips": ["role-checked", "tenant-scoped", "FIFO"]}, first, hold=32)
    return emit.finish()


# ----------------------------------------------------------------------------- 2. dynamic RBAC

AI_TOOLS = {"owner": 58, "manager": 65, "supervisor": 27, "cashier": 31, "cook": 26}
PAGE_WORDS = {"Current", "Stages", "Availability", "Shifts", "Branch", "My", "All", "Machine", "Order",
              "Sales", "Menu", "Create", "Bill"}
GROUP_TITLES = {"Inventory", "Scheduling", "Machines", "Prediction", "Order"}


def title_pills(names, active):
    """Pills at the right of the title row; the active one is filled."""
    def top(d):
        f, x = font(13, "sb"), px(WIN_X + WIN_W)
        for i in reversed(range(len(names))):
            w_ = d.textlength(names[i], font=f) + px(22)
            on = i == active
            d.rounded_rectangle((x - w_, px(17), x, px(43)), radius=px(13),
                                fill=AMBER if on else mix(BG0, AMBER, 0.10),
                                outline=AMBER if on else mix(BG0, AMBER, 0.38), width=px(1.2))
            d.text((x - w_ / 2, px(29.5)), names[i], font=f, fill=INK if on else (203, 213, 225), anchor="mm")
            x -= w_ + px(7)
    return top


def video_rbac(mp4=True):
    story = json.loads((STORY / "story.json").read_text())
    roles, change = story["rbac"], story["rbac_change"]
    src = lambda e: load(STORY / e["file"])
    st = Stage("Dynamic RBAC", AMBER)
    emit = Sink("dynamic-rbac", mp4)
    WIDE, SIDE, MENU = (0, 0, 1080), (0, 42, 760), (0, 0, 1160)
    names = [r["role"].capitalize() for r in roles]
    pills = lambda active: title_pills(names, active)

    first = intro(st, emit, src(roles[0]), WIDE, {
        "kicker": "DYNAMIC RBAC", "title": ["One app, five roles:", "permissions are data, not code"], "size": 42},
        top=pills(-1))

    # scene 1: the same app as seen by each role
    side = lambda r: box(3, 84, 249, 588)
    for i, r in enumerate(roles):
        # pages the role can open: the sidebar's page links, plus the Dashboard every role has
        # (the raw menu list also holds the brand header, section headings and the user footer)
        n_items, n_tools = 1 + sum(m.split()[0] in PAGE_WORDS and m not in GROUP_TITLES for m in r["menu"]), AI_TOOLS[r["role"]]
        cap = {"step": f"{i + 1}/5",
               "text": [(names[i], (252, 211, 77)), ("  ·  ", GREY), f"{n_items} pages", ("  ·  ", GREY),
                        (f"{n_tools} AI tools", (94, 234, 212))],
               "sub": "Same app, same code: each role's sidebar is built from its permissions"}
        if i:
            for k in range(1, 5):
                emit(st.frame((src(roles[i - 1]), src(r), ease(k / 5)), WIDE, cap=cap, top=pills(i),
                              draw=lambda c: c.glow(side(r), AMBER, a=0.5 + 0.5 * k / 5, width=3, radius=12)), 2)
        for k in range(6):
            emit(st.frame(src(r), WIDE, cap=cap, top=pills(i),
                          draw=lambda c: c.glow(side(r), AMBER, a=1 - 0.5 * k / 6, width=3, radius=12)), 2)
        emit(st.frame(src(r), WIDE, cap=cap, top=pills(i),
                      draw=lambda c: c.glow(side(r), AMBER, a=0.5, width=3, radius=12)), 20 if i else 24)

    # scene 2: change the Cook role, the UI and the AI tool list follow
    cook, after, menu = change
    hl, top = after["highlight"], pills(4)
    counter = lambda t=0.0, chip_a=0.0, flash=0.0: {"a": AI_TOOLS["cook"], "b": AI_TOOLS["cook"] + 1, "t": t,
                                                    "chip": "+ list_menu", "chip_a": chip_a, "flash": flash}
    heading = "Change a role, and the UI and the AI follow"
    cap = {"step": "1/3", "text": [("Cook", (252, 211, 77)), " today: no Order section"], "sub": heading,
           "counter": counter()}
    gap = box(hl["x"] + 8, hl["y"] + 4, hl["width"] - 16, hl["height"] - 8)
    move(st, emit, src(cook), WIDE, SIDE, 9, cap=cap, top=top,
         draw=lambda c: c.glow(side(None), AMBER, a=0.5, width=3, radius=12))
    for k in range(6):
        emit(st.frame(src(cook), SIDE, cap=cap, top=top, draw=lambda c: (
            c.glow(gap, GREY, a=0.35 + 0.65 * pulse(k, 6), width=2.5, radius=10, blur=5),
            c.tag("no Order section", gap["x"] + gap["width"] / 2, hl["y"] + hl["height"] / 2, (51, 65, 85), fg=WHITE, anchor="mm"))), 2)
    emit(st.frame(src(cook), SIDE, cap=cap, top=top, draw=lambda c: (
        c.glow(gap, GREY, a=0.35, width=2.5, radius=10, blur=5),
        c.tag("no Order section", gap["x"] + gap["width"] / 2, hl["y"] + hl["height"] / 2, (51, 65, 85), fg=WHITE, anchor="mm"))), 16)

    cap = {"step": "2/3", "text": ["Owner grants Cook ", ("menu: read", (252, 211, 77)), " → Order appears"],
           "sub": heading, "counter": counter()}
    new = lambda c, a=1.0, fill=0.0, p=5.0: (
        c.glow(hl, AMBER, a=a, width=3.5, pad=p, radius=12, blur=10, fill_a=fill),
        c.tag("new", 206, hl["y"] + 24, AMBER, anchor="rm", size=13.5, a=a))
    for k in range(1, 6):
        emit(st.frame((src(cook), src(after), ease(k / 6)), SIDE, cap=cap, top=top,
                      draw=lambda c: new(c, a=k / 6, fill=0.10 * k / 6)), 2)
    for k in range(18):                                          # two amber pulses, counter rolls 26 -> 27
        ph = pulse(k % 9, 9)
        cap["counter"] = counter(t=min(1, k / 7), chip_a=min(1, max(0, (k - 6) / 5)), flash=max(0, 1 - abs(k - 7) / 6))
        emit(st.frame(src(after), SIDE, cap=cap, top=top,
                      draw=lambda c: new(c, fill=0.16 * (1 - ph) if k < 9 else 0.0, p=5 + 6 * ph)), 2)
    cap["counter"] = counter(t=1, chip_a=1)
    emit(st.frame(src(after), SIDE, cap=cap, top=top, draw=lambda c: new(c)), 26, poster=True)

    cap = {"step": "3/3", "text": "…and the Cook can open the live menu",
           "sub": "One permission row: the sidebar, the API and the AI tool list all follow",
           "counter": counter(t=1, chip_a=1)}
    for k in range(1, 11):
        emit(st.frame((src(after), src(menu), ease(min(1, k / 6))), cam_mix(SIDE, MENU, k / 10), cap=cap, top=top,
                      draw=lambda c: c.glow(hl, AMBER, a=1 - 0.4 * k / 10, width=3, radius=12)), 2)
    emit(st.frame(src(menu), MENU, cap=cap, top=top, draw=lambda c: c.glow(hl, AMBER, a=0.6, width=3, radius=12)), 34)
    outro(st, emit, src(menu), MENU, {
        "kicker": "ONE MATRIX", "title": ["Role → Permission(feature, action)"], "size": 38,
        "sub": "the same matrix drives", "chips": ["the web app", "the API", "the AI"]}, first, hold=40, top=pills(-1))
    return emit.finish()


# ----------------------------------------------------------------------------- 3. auto schedule

def video_schedule(mp4=True):
    sc = json.loads((STORY / "story.json").read_text())["schedule"]
    s = lambda i: load(STORY / sc[i]["file"])
    st = Stage("Automatic scheduling", TEAL, "Scheduler · one transaction")
    emit = Sink("auto-schedule", mp4)
    FULL, BTN, ROSTER, PAY, GAPS = (0, 0, 1440), (262, 96, 760), (288, 187.5, 1140), (290, 328, 740), (490, 240, 780)
    btn, table = sc[0]["highlight"], sc[10]["highlight"]
    click = (btn["x"] + btn["width"] * 0.56, btn["y"] + btn["height"] * 0.62)
    done = next(i for i, e in enumerate(sc) if e["kind"] == "hold" and i > 1)          # the finished roster
    spin = next(i for i, e in enumerate(sc) if e["kind"] == "build")                   # first build frame

    first = intro(st, emit, s(0), FULL, {"kicker": "WORKFORCE  ·  BRANCH SCHEDULE",
                                         "title": ["A whole day's roster", "in one click"]})

    cap = {"step": "1/5", "text": "An empty day: nobody is scheduled yet"}
    start = (760, 470)
    for i in range(1, 10):
        t = ease(i / 9)
        emit(st.frame(s(0), cam_mix(FULL, BTN, i / 9), cap=cap, draw=lambda c: (
            c.glow(btn, TEAL, a=0.5 * t, pad=5), c.cursor(start[0], start[1]))), 2)
    for i in range(10):
        t = ease((i + 1) / 10)
        x, y = start[0] + (click[0] - start[0]) * t, start[1] + (click[1] - start[1]) * t
        emit(st.frame(s(0), BTN, cap=cap, draw=lambda c: (
            c.glow(btn, TEAL, a=0.5 + 0.5 * pulse(i, 10), pad=5 + 4 * pulse(i, 10)), c.cursor(x, y))), 2)

    cap = {"step": "2/5", "text": [("One click: ", (94, 234, 212)), "Create Schedule"],
           "sub": "Staffs every shift from the employees of this branch who are available"}
    emit(st.frame(s(1), BTN, cap=cap, draw=lambda c: (c.glow(btn, TEAL, a=0.8, pad=5), c.cursor(*click))), 6)
    for i in range(5):
        emit(st.frame(s(1), BTN, cap=cap, draw=lambda c: (
            c.glow(btn, TEAL, pad=5, fill_a=0.18 * (1 - i / 5)), c.ripple(click[0], click[1], i / 5, WHITE),
            c.ripple(click[0], click[1], i / 5 - 0.1, TEAL), c.cursor(*click))), 2)
    for i in range(1, 4):                                        # -> the app's own loading spinner
        emit(st.frame((s(1), s(spin), i / 3), BTN, cap=cap), 2)
    n = 12
    for i in range(1, n + 1):                                    # pull back while the roster fades in
        emit(st.frame((s(spin), s(done), ease((i - 4) / 7)), cam_mix(BTN, ROSTER, i / n), cap=cap,
                      draw=lambda c: c.glow(table, TEAL, a=max(0, (i - 6) / 6), width=3, pad=3, radius=14, blur=10)), 2)
    for i in range(6):
        emit(st.frame(s(done), ROSTER, cap=cap, draw=lambda c: c.glow(
            table, TEAL, a=1 - 0.75 * (i + 1) / 6, width=3, pad=3, radius=14, blur=10)), 2)
    emit(st.frame(s(done), ROSTER, cap=cap,
                  draw=lambda c: c.glow(table, TEAL, a=0.25, width=3, pad=3, radius=14, blur=10)), 12)

    cap = {"step": "3/5", "text": ["Fair by design: ", ("3 days in a row → a rest day", (94, 234, 212))],
           "sub": "…and whoever worked the fewest hours in the last two weeks is picked first"}
    emit(st.frame(s(done), ROSTER, cap=cap,
                  draw=lambda c: c.glow(table, TEAL, a=0.25, width=3, pad=3, radius=14, blur=10)), 50, poster=True)

    cap = {"step": "4/5", "text": [("Estimated pay", (94, 234, 212)), " per shift, weekly overtime included"],
           "sub": "Coverage badge: 1/1 = one supervisor needed, one assigned"}
    pay = [box(313, 402, 190, 26), box(317, 579, 182, 26), box(313, 756, 190, 26)]
    badge = box(526, 641, 36, 26)
    def pay_marks(c, a=1.0, p=0.0):
        for b in pay:
            c.glow(b, TEAL, a=a, width=2.5, pad=3 + p, radius=9, blur=6)
        c.glow(badge, TEAL, a=a, width=2.5, pad=3 + p, radius=9, blur=6)
        c.tag("1 of 1 staffed", badge["x"] + badge["width"], badge["y"] + badge["height"] / 2, TEAL, dx=12, a=a)
    for i in range(1, 10):
        emit(st.frame(s(done), cam_mix(ROSTER, PAY, i / 9), cap=cap, draw=lambda c: pay_marks(c, a=i / 9)), 2)
    for i in range(8):
        emit(st.frame(s(done), PAY, cap=cap, draw=lambda c: pay_marks(c, p=4 * pulse(i, 8))), 2)
    emit(st.frame(s(done), PAY, cap=cap, draw=pay_marks), 30)

    cap = {"step": "5/5", "chip": RED, "text": [("Red badge", (252, 129, 129)), " = still understaffed"],
           "sub": "Not enough available people: a manager can still add someone by hand"}
    red = [box(x, y, w_, 26) for x, y, w_ in ((967, 288, 35), (1187, 288, 35), (527, 465, 35), (967, 465, 39),
                                              (1187, 465, 35), (747, 642, 35), (967, 642, 35))]    # every red badge
    def red_marks(c, a=1.0, p=0.0):
        for b in red:
            c.glow(b, RED, a=a, width=2.5, pad=3 + p, radius=9, blur=6)
    for i in range(1, 9):
        emit(st.frame(s(done), cam_mix(PAY, GAPS, i / 8), cap=cap,
                      draw=lambda c: (pay_marks(c, a=1 - i / 8), red_marks(c, a=i / 8))), 2)
    for i in range(8):
        emit(st.frame(s(done), GAPS, cap=cap, draw=lambda c: red_marks(c, p=4 * pulse(i, 8))), 2)
    emit(st.frame(s(done), GAPS, cap=cap, draw=red_marks), 30)

    cap = {"step": "Saved", "text": "The whole day is written in one transaction: all or nothing"}
    toast = box(1036, 810, 388, 74)
    for i in range(1, 9):
        emit(st.frame(s(done), cam_mix(GAPS, ROSTER, i / 8), cap=cap, draw=lambda c: red_marks(c, a=1 - i / 8)), 2)
    for i in range(6):
        emit(st.frame(s(done), ROSTER, cap=cap,
                      draw=lambda c: c.glow(toast, TEAL, a=pulse(i, 6), pad=6 + 4 * i / 6, radius=12)), 2)
    emit(st.frame(s(done), ROSTER, cap=cap), 14)
    outro(st, emit, s(done), ROSTER, {"kicker": "THE SCHEDULER", "title": ["All-or-nothing"],
                                      "chips": ["one transaction", "per-branch"]}, first, hold=38)
    return emit.finish()


# ----------------------------------------------------------------------------- 4. roles in the admin

def video_roles(mp4=True):
    steps = json.loads((ADMIN / "admin_rbac.json").read_text())["steps"]
    img = lambda i: load(ADMIN / steps[i]["file"])
    st = Stage("Roles in the admin", AMBER)
    emit = Sink("roles-admin", mp4)
    pills = lambda active: title_pills(["Create a role", "Change a role", "The Cook's app"], active)
    LIST, ADD, PICK = (40, 0, 820), (610, 0, 820), (46, 104, 940)
    TOP, PICK2, SIDE, MENU = (36, 52, 820), (46, 112, 940), (0, 42, 760), (0, 0, 1160)
    YEL, MINT = (252, 211, 77), (74, 222, 128)
    hl = lambda i: steps[i]["highlight"]
    at = lambda i: steps[i]["mouse"]
    low = lambda b: (b["x"] + b["width"] - 13, b["y"] + b["height"] * 0.72)      # click point that keeps the label readable

    def fit(b, cam, m=14):
        """A footage box, cut to what the camera shows (the admin tables and panes are wider than the zoom)."""
        return box(b["x"], b["y"], min(b["x"] + b["width"], cam[0] + cam[2] - m) - b["x"], b["height"])

    def mark(c, b, a=1.0, col=AMBER, p=3.0):
        c.glow(b, col, a=a, width=2.5, pad=p, radius=7, blur=6)

    def glide(i, cam, a, b, n, cap, top, extra=None):
        """The cursor travels a -> b over frame i."""
        for k in range(1, n + 1):
            t = ease(k / n)
            x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            emit(st.frame(img(i), cam, cap=cap, top=top, draw=lambda c: (extra and extra(c, k / n), c.cursor(x, y))), 2)

    def click(i, cam, p, cap, top, extra=None, n=4):
        for k in range(n):
            emit(st.frame(img(i), cam, cap=cap, top=top, draw=lambda c: (
                extra and extra(c, 1.0), c.ripple(p[0], p[1], k / n, AMBER), c.cursor(*p))), 2)

    def count(a, b, t=1.0, chip="", chip_a=1.0, flash=0.0):
        return {"label": "PERMISSIONS", "color": AMBER, "hi": YEL, "a": a, "b": b, "t": t, "chip": chip,
                "chip_a": chip_a if chip else 0.0, "flash": flash, "chip_w": "+ customer order: create"}

    first = intro(st, emit, img(1), LIST, {
        "kicker": "DJANGO ADMIN  ·  ROLES", "title": ["Roles are data"],
        "sub": "Build a role in the admin, permission by permission"}, hold=22, top=pills(-1))

    # ---- 1/3 create a role
    top = pills(0)
    cap = {"step": "1/3", "text": "Roles are rows in the database",
           "sub": "Django admin › Authentication › Roles: four roles today"}
    rows = fit(hl(1), LIST)
    for k in range(6):
        emit(st.frame(img(1), LIST, cap=cap, top=top, draw=lambda c: mark(c, rows, a=(k + 1) / 6)), 2)
    emit(st.frame(img(1), LIST, cap=cap, top=top, draw=lambda c: mark(c, rows)), 8)
    cap = {"step": "1/3", "text": ["Click ", ("Add role", YEL)], "sub": cap["sub"]}
    btn, start = box(1306, 20, 94, 27), (700.0, 330.0)
    for k in range(1, 9):
        t = ease(k / 8)
        x, y = start[0] + (at(1)[0] - start[0]) * t, start[1] + (at(1)[1] - start[1]) * t
        emit(st.frame(img(1), cam_mix(LIST, ADD, k / 8), cap=cap, top=top, draw=lambda c: (
            mark(c, rows, a=max(0.0, 1 - 2.5 * t)), c.glow(btn, AMBER, a=t, width=2.5, pad=4, radius=18, blur=6), c.cursor(x, y))), 2)
    click(1, ADD, at(1), cap, top, extra=lambda c, t: c.glow(btn, AMBER, width=2.5, pad=4, radius=18, blur=6))

    cap = {"step": "1/3", "text": ["A role = ", ("a type", YEL), " + ", ("a set of permissions", YEL)],
           "sub": "Pick the employee type, then add permissions one by one", "counter": count(0, 0)}
    for k in range(1, 6):
        emit(st.frame((img(1), img(2), ease(k / 5)), cam_mix(ADD, PICK, k / 5), cap=cap, top=top), 2)
    pick = low(hl(3))
    glide(2, PICK, (960.0, 150.0), pick, 6, cap, top, extra=lambda c, t: mark(c, hl(3), a=t))
    click(3, PICK, pick, cap, top, extra=lambda c, t: mark(c, hl(3)))
    emit(st.frame(img(3), PICK, cap=cap, top=top, draw=lambda c: (mark(c, hl(3)), c.cursor(*pick))), 6)

    # the first permission at normal pace: filter, select, move across
    name = lambda i: steps[i]["caption"]
    field = box(277, 265, 495, 28)
    cap = {"step": "1/3", "text": ["Search, select, move across: ", (name(5), YEL)],
           "sub": "Each permission is one feature + one action", "counter": count(0, 0)}
    glide(3, PICK, pick, at(4), 4, cap, top, extra=lambda c, t: mark(c, hl(3), a=1 - t))
    for k in range(4):
        emit(st.frame(img(4), PICK, cap=cap, top=top, draw=lambda c: (mark(c, field, a=1 - 0.4 * k / 4), c.cursor(*at(4)))), 2)
    glide(4, PICK, at(4), at(5), 3, cap, top, extra=lambda c, t: mark(c, field, a=0.6 * (1 - t)))
    click(5, PICK, at(5), cap, top, extra=lambda c, t: mark(c, hl(5)))
    emit(st.frame(img(5), PICK, cap=cap, top=top, draw=lambda c: (mark(c, hl(5)), c.cursor(*at(5)))), 4)
    glide(5, PICK, at(5), at(6), 4, cap, top, extra=lambda c, t: mark(c, hl(5), a=1 - 0.5 * t))
    for k in range(5):
        cap["counter"] = count(0, 1, t=(k + 1) / 5, chip="+ " + name(5), chip_a=(k + 1) / 5, flash=pulse(k, 5))
        emit(st.frame(img(6), PICK, cap=cap, top=top, draw=lambda c: (
            mark(c, fit(hl(6), PICK)), c.ripple(at(6)[0], at(6)[1], k / 5, AMBER), c.cursor(*at(6)))), 2)
    cap["counter"] = count(0, 1, chip="+ " + name(5))
    emit(st.frame(img(6), PICK, cap=cap, top=top, draw=lambda c: (mark(c, fit(hl(6), PICK)), c.cursor(*at(6)))), 6)

    # ...the other four, fast-forward: the Chosen list grows
    cap = {"step": "1/3", "text": "…then four more, the same way",
           "sub": "Fast-forward: every one is a real click in the admin", "counter": cap["counter"]}
    for n, i in enumerate((7, 10, 13, 16), start=2):
        emit(st.frame(img(i), PICK, cap=cap, top=top, draw=lambda c: (mark(c, field, a=0.7), c.cursor(*at(i)))), 4)
        emit(st.frame(img(i + 1), PICK, cap=cap, top=top,
                      draw=lambda c: (mark(c, hl(i + 1)), c.cursor(*at(i + 1)))), 4)
        for k in range(2):
            cap["counter"] = count(n - 1, n, t=(k + 1) / 2, chip="+ " + name(i + 1), flash=1 - k / 2)
            emit(st.frame(img(i + 2), PICK, cap=cap, top=top,
                          draw=lambda c: (mark(c, fit(hl(i + 2), PICK)), c.cursor(*at(i + 2)))), 2)
    chosen = fit(box(hl(6)["x"], hl(6)["y"], hl(6)["width"], hl(18)["y"] + hl(18)["height"] - hl(6)["y"]), PICK)
    cap = {"step": "1/3", "text": ["Five permissions chosen: ", ("that is the whole role", YEL)],
           "sub": "No code was written: the role is only these rows", "counter": count(4, 5, chip="+ " + name(17))}
    for k in range(6):
        emit(st.frame(img(18), PICK, cap=cap, top=top, draw=lambda c: (
            mark(c, chosen, p=3 + 4 * pulse(k, 6)), c.cursor(*at(18)))), 2)
    emit(st.frame(img(18), PICK, cap=cap, top=top, draw=lambda c: (mark(c, chosen), c.cursor(*at(18)))), 8, poster=True)

    # save -> the roles list, with the new row
    cap = {"step": "1/3", "text": ["Save the role"], "sub": "One click writes it to the database",
           "counter": cap["counter"]}
    save = low(hl(19))
    glide(19, PICK, at(18), save, 6, cap, top,
          extra=lambda c, t: (mark(c, chosen, a=1 - t), mark(c, hl(19), a=t)))
    click(19, PICK, save, cap, top, extra=lambda c, t: mark(c, hl(19)))
    cap = {"step": "1/3", "text": [("Saved. ", MINT), "A new role with 5 permissions"],
           "sub": "Roles are listed by their type: the new row is the one with 5"}
    row = fit(hl(20), TOP)
    new_row = lambda c, a=1.0, p=3.0: (
        mark(c, row, a=a, p=p), c.tag("new", row["x"] + row["width"] - 8, row["y"] + row["height"] / 2, AMBER,
                                      anchor="rm", size=13.5, a=a))
    for k in range(1, 6):
        emit(st.frame((img(19), img(20), ease(k / 5)), cam_mix(PICK, TOP, k / 5), cap=cap, top=top,
                      draw=lambda c: new_row(c, a=k / 5)), 2)
    for k in range(6):
        emit(st.frame(img(20), TOP, cap=cap, top=top, draw=lambda c: new_row(c, p=3 + 4 * pulse(k, 6))), 2)
    emit(st.frame(img(20), TOP, cap=cap, top=top, draw=new_row), 16)

    # ---- 2/3 change a live role
    top = pills(1)
    grant = "+ " + name(23)
    cap = {"step": "2/3", "text": ["Now change a live role: open ", ("Cook", YEL)],
           "sub": "19 permissions today, and no access to the menu", "counter": count(19, 19)}
    kind = box(hl(3)["x"], hl(3)["y"] + hl(22)["y"] - hl(4)["y"], hl(3)["width"], hl(3)["height"])   # the type select
    field2 = box(field["x"], field["y"] + hl(22)["y"] - hl(4)["y"], field["width"], field["height"])
    for k in range(1, 6):
        emit(st.frame((img(20), img(21), ease(k / 5)), cam_mix(TOP, PICK2, k / 5), cap=cap, top=top,
                      draw=lambda c: mark(c, kind, a=k / 5)), 2)
    emit(st.frame(img(21), PICK2, cap=cap, top=top, draw=lambda c: mark(c, kind)), 8)
    cap = {"step": "2/3", "text": ["Grant ", (name(23), YEL), ": search, select, move across"],
           "sub": "It leaves Available and joins the Cook's Chosen permissions", "counter": count(19, 19)}
    glide(21, PICK2, (960.0, 250.0), at(22), 4, cap, top, extra=lambda c, t: mark(c, kind, a=1 - t))
    for k in range(4):
        emit(st.frame(img(22), PICK2, cap=cap, top=top, draw=lambda c: (mark(c, field2, a=1 - 0.4 * k / 4), c.cursor(*at(22)))), 2)
    glide(22, PICK2, at(22), at(23), 3, cap, top, extra=lambda c, t: mark(c, field2, a=0.6 * (1 - t)))
    click(23, PICK2, at(23), cap, top, extra=lambda c, t: mark(c, hl(23)))
    emit(st.frame(img(23), PICK2, cap=cap, top=top, draw=lambda c: (mark(c, hl(23)), c.cursor(*at(23)))), 4)
    glide(23, PICK2, at(23), at(24), 4, cap, top, extra=lambda c, t: mark(c, hl(23), a=1 - 0.5 * t))
    for k in range(5):
        cap["counter"] = count(19, 20, t=(k + 1) / 5, chip=grant, chip_a=(k + 1) / 5, flash=pulse(k, 5))
        emit(st.frame(img(24), PICK2, cap=cap, top=top, draw=lambda c: (
            c.ripple(at(24)[0], at(24)[1], k / 5, AMBER), c.cursor(*at(24)))), 2)
    cap["counter"] = count(19, 20, chip=grant)
    emit(st.frame(img(24), PICK2, cap=cap, top=top, draw=lambda c: c.cursor(*at(24))), 8)
    cap = {"step": "2/3", "text": [("Saved: ", MINT), "no deploy, no restart"],
           "sub": "Cook now has 20 permissions: the change is a row, not a release", "counter": cap["counter"]}
    row = fit(hl(25), TOP)
    for k in range(1, 6):
        emit(st.frame((img(24), img(25), ease(k / 5)), cam_mix(PICK2, TOP, k / 5), cap=cap, top=top,
                      draw=lambda c: mark(c, row, a=k / 5)), 2)
    for k in range(6):
        emit(st.frame(img(25), TOP, cap=cap, top=top, draw=lambda c: mark(c, row, p=3 + 4 * pulse(k, 6))), 2)
    emit(st.frame(img(25), TOP, cap=cap, top=top, draw=lambda c: mark(c, row)), 16)

    # ---- 3/3 the Cook's app, before and after (the AI tool list follows: 26 -> 27)
    top, order = pills(2), hl(26)
    tools = lambda t=0.0, chip_a=0.0, flash=0.0: {"a": AI_TOOLS["cook"], "b": AI_TOOLS["cook"] + 1, "t": t,
                                                  "chip": "+ list_menu", "chip_a": chip_a, "flash": flash}
    cap = {"step": "3/3", "text": ["The ", ("Cook", YEL), "'s app before: no Order section"],
           "sub": "The sidebar is built from the role's permissions", "counter": tools()}
    gap = box(order["x"] + 8, order["y"] + 4, order["width"] - 16, order["height"] - 8)
    none = lambda c, a=1.0: (
        c.glow(gap, GREY, a=a, width=2.5, radius=10, blur=5),
        c.tag("no Order section", gap["x"] + gap["width"] / 2, order["y"] + order["height"] / 2, (51, 65, 85),
              fg=WHITE, anchor="mm", a=min(1.0, a * 2)))
    for k in range(1, 6):
        emit(st.frame((img(25), img(0), ease(k / 5)), cam_mix(TOP, SIDE, k / 5), cap=cap, top=top,
                      draw=lambda c: none(c, a=0.5 * k / 5)), 2)
    for k in range(4):
        emit(st.frame(img(0), SIDE, cap=cap, top=top, draw=lambda c: none(c, a=0.4 + 0.6 * pulse(k, 4))), 2)
    emit(st.frame(img(0), SIDE, cap=cap, top=top, draw=lambda c: none(c, a=0.4)), 10)

    cap = {"step": "3/3", "text": ["The Cook signs in again: ", ("Order › Menu", YEL), " is there"],
           "sub": "The AI follows too: the Cook's MCP tools gain list_menu", "counter": tools()}
    new = lambda c, a=1.0, fill=0.0, p=5.0: (
        c.glow(order, AMBER, a=a, width=3.5, pad=p, radius=12, blur=10, fill_a=fill),
        c.tag("new", 206, order["y"] + 24, AMBER, anchor="rm", size=13.5, a=a))
    for k in range(1, 6):
        emit(st.frame((img(0), img(26), ease(k / 6)), SIDE, cap=cap, top=top,
                      draw=lambda c: new(c, a=k / 6, fill=0.10 * k / 6)), 2)
    for k in range(14):
        ph = pulse(k % 7, 7)
        cap["counter"] = tools(t=min(1, k / 7), chip_a=min(1, max(0, (k - 6) / 5)), flash=max(0, 1 - abs(k - 7) / 6))
        emit(st.frame(img(26), SIDE, cap=cap, top=top,
                      draw=lambda c: new(c, fill=0.16 * (1 - ph) if k < 7 else 0.0, p=5 + 6 * ph)), 2)
    cap["counter"] = tools(t=1, chip_a=1)
    emit(st.frame(img(26), SIDE, cap=cap, top=top, draw=lambda c: new(c)), 14)

    cap = {"step": "3/3", "text": "…and the live menu opens",
           "sub": "One permission row: the web app, the API and the AI all follow", "counter": tools(t=1, chip_a=1)}
    for k in range(1, 9):
        emit(st.frame((img(26), img(27), ease(min(1, k / 5))), cam_mix(SIDE, MENU, k / 8), cap=cap, top=top,
                      draw=lambda c: c.glow(order, AMBER, a=1 - 0.4 * k / 8, width=3, radius=12)), 2)
    emit(st.frame(img(27), MENU, cap=cap, top=top, draw=lambda c: c.glow(order, AMBER, a=0.6, width=3, radius=12)), 18)
    outro(st, emit, img(27), MENU, {
        "kicker": "ROLES ARE DATA", "title": ["As many roles as your org needs.", "Any permissions."], "size": 38,
        "sub": "enforced by", "chips": ["the API", "the web app", "the AI"]}, first, hold=34, top=pills(-1))
    return emit.finish()


VIDEOS = {"dnd": video_dnd, "rbac": video_rbac, "schedule": video_schedule, "roles": video_roles}

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    for key in args or list(VIDEOS):
        VIDEOS[key](mp4="--no-mp4" not in sys.argv)
