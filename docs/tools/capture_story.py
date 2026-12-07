"""Raw footage for the README videos (dynamic RBAC, automatic scheduling), at 2x DPR.

Runs against the demo stack only (see capture_dnd.py for how to start it), and
restores every change it makes to the demo database copy.

    py -3.11 docs/tools/capture_story.py build/story

Writes PNG frames plus a story.json with, per frame, what to highlight (CSS-px boxes;
multiply by "scale" for image pixels) and a suggested caption.
"""

from __future__ import annotations

import json
import sqlite3
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

WEB, API = "http://127.0.0.1:5180", "http://127.0.0.1:8776/api/"
ROOT = Path(__file__).resolve().parents[2]
ACC = json.loads((ROOT / "backend/devtools/.demo_accounts.json").read_text())
HARNESS = json.loads((ROOT / "backend/devtools/.test_backend.json").read_text())
assert HARNESS["demo"], "refusing to run: the harness is not in DEMO_DATA mode"
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "build/story")
SCALE = 2
GROUPS = ["Inventory", "Scheduling", "Machines", "Prediction", "Order"]
ROLES = ["owner", "manager", "supervisor", "cashier", "cook"]
MENU_READ_PERMISSION, COOK_ROLE = 42, 4          # menu_item.read, role of employee_type=cook

story: dict = {"scale": SCALE, "viewport": [1440, 900], "rbac": [], "rbac_change": [], "schedule": []}


def db(sql: str, params=()):
    con = sqlite3.connect(HARNESS["db_path"], timeout=10)
    try:
        rows = con.execute(sql, params).fetchall()
        con.commit()
        return rows
    finally:
        con.close()


def api(path, token=None, body=None, method=None):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body else None, method=method,
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": f"Bearer {token}"} if token else {})})
    with urllib.request.urlopen(req) as r:
        raw = r.read()
        return json.loads(raw) if raw else None


def box(page, locator):
    b = locator.bounding_box()
    return b and {k: round(v, 1) for k, v in b.items()}


def union(a: dict, b: dict) -> dict:
    x0, y0 = min(a["x"], b["x"]), min(a["y"], b["y"])
    x1 = max(a["x"] + a["width"], b["x"] + b["width"])
    y1 = max(a["y"] + a["height"], b["y"] + b["height"])
    return {"x": x0 - 8, "y": y0 - 6, "width": x1 - x0 + 16, "height": y1 - y0 + 12}


def shot(page, folder: str, name: str) -> str:
    path = OUT / folder / f"{name}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=path)
    return f"{folder}/{name}.png"


def sign_in(page, role: str):
    page.context.clear_cookies()
    page.goto(WEB + "/login")
    page.evaluate("localStorage.clear()")
    page.goto(WEB + "/login")
    page.fill("#phoneNumber", ACC[role])
    page.fill("#password", ACC["password"])
    page.click("button[type=submit]")
    page.wait_for_url(WEB + "/")
    page.wait_for_timeout(1500)


def expand_sidebar(page) -> list[str]:
    for g in GROUPS:
        loc = page.locator("[data-sidebar]").get_by_text(g, exact=True)
        if loc.count():
            loc.first.click()
            page.wait_for_timeout(250)
    page.mouse.move(1300, 850)
    page.wait_for_timeout(400)
    items = page.locator("[data-sidebar='menu-sub-button'], [data-sidebar='menu-button']").all_inner_texts()
    return [i.strip() for i in items if i.strip()]


with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge")
    page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=SCALE)

    # ---------------------------------------------------------- 1. five roles, one app
    for role in ROLES:
        sign_in(page, role)
        items = expand_sidebar(page)
        story["rbac"].append({"role": role, "file": shot(page, "rbac", role), "menu": items,
                              "sidebar": box(page, page.locator("[data-sidebar='sidebar']").first)})
        print(role, len(items), "menu entries")

    # ---------------------------------------------------- 2. change a role, live
    before = story["rbac"][-1]
    db("INSERT OR IGNORE INTO authentication_role_permissions (role_id, permission_id) VALUES (?, ?)",
       (COOK_ROLE, MENU_READ_PERMISSION))
    try:
        sign_in(page, "cook")
        items = expand_sidebar(page)
        order = page.locator("[data-sidebar]").get_by_text("Order", exact=True).first
        menu_item = page.locator("[data-sidebar]").get_by_text("Menu", exact=True)
        if not menu_item.first.is_visible():          # the new section can render after expand_sidebar ran
            order.click()
            menu_item.first.wait_for(state="visible")
            page.mouse.move(1300, 850)
            page.wait_for_timeout(400)
            items = expand_sidebar.__wrapped__(page) if hasattr(expand_sidebar, "__wrapped__") else items + ["Menu"]
        story["rbac_change"] = [
            {"file": before["file"], "caption": "Cook today: no menu access", "highlight": None},
            {"file": shot(page, "rbac", "cook_after"), "menu": items,
             "caption": "Owner grants Cook 'menu: read' -> the Order section appears",
             "highlight": union(box(page, order), box(page, page.locator("[data-sidebar]").get_by_text("Menu", exact=True).first))},
        ]
        page.get_by_text("Menu", exact=True).first.click()
        page.wait_for_timeout(1800)
        story["rbac_change"].append({"file": shot(page, "rbac", "cook_menu"), "highlight": None,
                                     "caption": "...and the Cook can open the live menu"})
    finally:
        db("DELETE FROM authentication_role_permissions WHERE role_id = ? AND permission_id = ?",
           (COOK_ROLE, MENU_READ_PERMISSION))

    # ------------------------------------------------- 3. automatic scheduling
    token = api("auth/login/", body={"mobile_no": ACC["manager"], "password": ACC["password"]})["token"]
    today = __import__("datetime").date.today().isoformat()
    api(f"schedule/branch-schedule/{today}/", token, method="DELETE")      # start from an empty day
    try:
        sign_in(page, "manager")
        page.locator("[data-sidebar]").get_by_text("Scheduling", exact=True).first.click()
        page.wait_for_timeout(300)
        page.get_by_text("Branch Schedule", exact=True).first.click()
        create = page.get_by_role("button", name="Create Schedule")
        create.wait_for()
        page.wait_for_timeout(800)
        sched = story["schedule"]
        sched.append({"file": shot(page, "schedule", "s00_empty"), "caption": "An empty day, 7 shifts to staff",
                      "highlight": box(page, create), "kind": "hold"})
        create.hover()
        sched.append({"file": shot(page, "schedule", "s01_hover"), "caption": "One click: Create Schedule",
                      "highlight": box(page, create), "kind": "click", "mouse": None})
        create.click()
        for i in range(8):                                   # the request and the table rendering in
            page.wait_for_timeout(150)
            sched.append({"file": shot(page, "schedule", f"s{2 + i:02d}_build"), "kind": "build",
                          "caption": "Picks available staff, rests anyone on a 3-day streak, balances hours",
                          "highlight": None})
        page.wait_for_selector("table")
        page.wait_for_timeout(900)
        table = page.locator("table").first
        sched.append({"file": shot(page, "schedule", "s10_done"), "kind": "hold",
                      "caption": "Every shift staffed per role, with estimated pay (overtime included)",
                      "highlight": box(page, table)})
        scroller = "document.querySelector('main') || document.scrollingElement"
        height = page.evaluate(f"(() => {{ const el = {scroller}; return el.scrollHeight - el.clientHeight }})()")
        steps = 14
        for i in range(1, steps + 1):                        # pan down through the roster
            page.evaluate(f"(() => {{ const el = {scroller}; el.scrollTop = {height * i / steps} }})()")
            page.wait_for_timeout(80)
            sched.append({"file": shot(page, "schedule", f"s{10 + i:02d}_scroll"), "kind": "pan",
                          "caption": "Every shift staffed per role, with estimated pay (overtime included)",
                          "highlight": None})
        print("schedule frames:", len(sched), "| roster scroll px:", height)
    finally:
        api(f"schedule/branch-schedule/{today}/", token, method="DELETE")
    browser.close()

(OUT / "story.json").write_text(json.dumps(story, indent=1))
print("->", OUT / "story.json")
