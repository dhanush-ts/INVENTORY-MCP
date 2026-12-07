"""Record the Stages board's drag-and-drop as frames + metadata (for make_dnd_anim.py).

Drives a REAL drag in Edge against the demo stack:
  backend : DEMO_DATA=1 EXTRA_CORS_ORIGINS=http://127.0.0.1:5180 python devtools/run_test_backend.py 8776
  frontend: npx vite --mode demo --port 5180 --host 127.0.0.1

    py -3.11 docs/tools/capture_dnd.py  build/dnd

Storyline (ends where it starts, so the animation loops seamlessly):
  1. drag a box Freezer -> Kitchen            : saved, success toast
  2. drag the NEWER of two boxes of a material: the API's FIFO rule refuses, card snaps back
  3. drag the first box back to Freezer
"""

from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

WEB = "http://127.0.0.1:5180"
API = "http://127.0.0.1:8776/api/"
ROOT = Path(__file__).resolve().parents[2]
ACC = json.loads((ROOT / "backend/devtools/.demo_accounts.json").read_text())
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "build/dnd")
OUT.mkdir(parents=True, exist_ok=True)
SCALE = 2   # boxes/mouse in frames.json are CSS px; multiply by SCALE for image pixels


def api(path: str, token: str | None = None, body: dict | None = None):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": f"Bearer {token}"} if token else {})})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


token = api("auth/login/", body={"mobile_no": ACC["owner"], "password": ACC["password"]})["token"]
branch = api("restaurant/branch/", token)["branches"][0]["id"]
boxes = api(f"inventory/stock-list/?branch={branch}", token)
stages = {s["stage"]: s["id"] for s in api(f"inventory/add-info/?branch={branch}", token)["stages"]}
src_stage, dst_stage = "Freezer", "Kitchen"
in_src = [b for b in boxes if b["stage"] == src_stage and b["condition"] == "Good"]
by_mat: dict[str, list] = {}
for b in in_src:
    by_mat.setdefault(b["raw_material"]["name"], []).append(b)
# a material with exactly one box moves freely; one with two boxes demonstrates FIFO
mover = next(v[0] for v in by_mat.values() if len(v) == 1)
pair = next(sorted(v, key=lambda b: (b["expiry_at"] or "", b["last_scanned_at"] or "")) for v in by_mat.values()
            if len(v) >= 2)
newer = pair[-1]
print("mover:", mover["raw_material"]["name"], "| fifo demo:", newer["raw_material"]["name"])

frames: list[dict] = []


def snap(page, caption: str, mouse=None, card_id=None, target=None, hold: int = 1):
    """Screenshot + what to highlight on it."""
    path = OUT / f"f{len(frames):04d}.png"
    page.screenshot(path=path)
    card = page.locator(f'[data-rbd-draggable-id="{card_id}"]').bounding_box() if card_id else None
    tgt = None
    if target:
        tgt = page.locator(f'[data-rbd-droppable-id="{stages[target]}"]').locator("xpath=..").bounding_box()
    frames.append({"file": path.name, "caption": caption, "mouse": mouse, "card": card, "target": tgt, "hold": hold})


def drag(page, card_id: str, to_stage: str, caption_drag: str, caption_drop: str, steps: int = 22):
    # grab the card by its grip handle, as a person would (only the handle starts a drag)
    handle = page.locator(f'[data-rbd-drag-handle-draggable-id="{card_id}"]')
    handle.scroll_into_view_if_needed()
    hb = handle.bounding_box()
    col = page.locator(f'[data-rbd-droppable-id="{stages[to_stage]}"]').bounding_box()
    sx, sy = hb["x"] + hb["width"] / 2, hb["y"] + hb["height"] / 2
    tx, ty = col["x"] + col["width"] / 2, col["y"] + min(col["height"] - 40, 260)
    page.mouse.move(sx, sy)
    snap(page, caption_drag, (sx, sy), card_id, None, hold=4)
    page.mouse.down()
    page.mouse.move(sx + 8, sy + 4, steps=2)            # past react-beautiful-dnd's drag threshold
    page.wait_for_timeout(120)
    for i in range(1, steps + 1):
        t = i / steps
        e = t * t * (3 - 2 * t)                          # ease in-out
        x, y = sx + (tx - sx) * e, sy + (ty - sy) * e
        page.mouse.move(x, y)
        snap(page, caption_drag, (x, y), card_id, to_stage if t > 0.45 else None)
    page.mouse.up()
    for i in range(10):                                   # drop animation + toast
        page.wait_for_timeout(90)
        snap(page, caption_drop, (tx, ty), card_id, None, hold=1 if i < 9 else 14)


with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge")
    page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=SCALE)
    page.goto(WEB + "/login")
    page.fill("#phoneNumber", ACC["owner"])
    page.fill("#password", ACC["password"])
    page.click("button[type=submit]")
    page.wait_for_url(WEB + "/")
    page.get_by_text("Inventory", exact=True).first.click()
    page.wait_for_timeout(300)
    page.get_by_text("Stages", exact=True).first.click()
    page.wait_for_selector("[data-rbd-draggable-id]")
    page.wait_for_timeout(1500)

    name, fifo_name = mover["raw_material"]["name"], newer["raw_material"]["name"]
    snap(page, "Stock boxes live on a board, one column per stage", hold=12)
    drag(page, mover["id"], dst_stage, f"Drag the {name} box from {src_stage} to {dst_stage}",
         "Saved instantly: the API checks the role and the tenant, then moves the box")
    drag(page, newer["id"], dst_stage, f"Now try the newer {fifo_name} box...",
         f"FIFO rule: the API refuses, the older {fifo_name} must go first")
    drag(page, mover["id"], src_stage, f"Drag {name} back to {src_stage}", "Every move is one PATCH to the API")
    browser.close()

(OUT / "frames.json").write_text(json.dumps(frames, indent=1))
(OUT / "meta.json").write_text(json.dumps({"scale": SCALE, "viewport": [1440, 900]}))
# leave the demo data exactly as it was
assert next(b for b in api(f"inventory/stock-list/?branch={branch}", token) if b["id"] == mover["id"])["stage"] == src_stage
print(f"{len(frames)} frames -> {OUT}")
