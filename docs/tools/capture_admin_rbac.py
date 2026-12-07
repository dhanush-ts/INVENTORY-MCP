"""Raw footage for the "roles are data" video: the real Django admin, at 2x DPR.

  1. Admin > Roles > Add role: pick a type, then add permissions one by one in the
     two-pane picker, Save -> the new role is listed with its permission count.
  2. Open the Cook role, add "menu item: read", Save.
  3. The Cook signs in to the web app: the Order > Menu section is now there.

Runs against the demo stack only (DEMO_DATA=1 on :8776, web on :5180). A temporary
admin login is created in the demo database COPY with a random password that is
never printed, and everything this script changes is removed again at the end.

    py -3.11 docs/tools/capture_admin_rbac.py build/admin_rbac
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

ADMIN, WEB = "http://127.0.0.1:8776/admin/", "http://127.0.0.1:5180"
ROOT = Path(__file__).resolve().parents[2]
ACC = json.loads((ROOT / "backend/devtools/.demo_accounts.json").read_text())
HARNESS = json.loads((ROOT / "backend/devtools/.test_backend.json").read_text())
assert HARNESS["demo"], "refusing to run: the harness is not in DEMO_DATA mode"
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "build/admin_rbac")
SCALE = 2
USER = "demo-admin"
NEW_ROLE_TYPE = "supervisor"
NEW_ROLE_PERMISSIONS = [("stock", "stock: read"), ("qr", "qr code: read"), ("qr", "qr code: update"),
                        ("menu", "menu item: read"), ("order", "customer order: create")]
GROUPS = ["Inventory", "Scheduling", "Machines", "Prediction", "Order"]
COOK_ROLE, MENU_READ = 4, 42

steps: list[dict] = []


def db(sql: str, params=()):
    con = sqlite3.connect(HARNESS["db_path"], timeout=10)
    try:
        rows = con.execute(sql, params).fetchall()
        con.commit()
        return rows
    finally:
        con.close()


def django_hash(password: str) -> str:
    salt, iterations = secrets.token_hex(8), 870000
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), iterations)
    return f"pbkdf2_sha256${iterations}${salt}${base64.b64encode(dk).decode()}"


def box(locator):
    b = locator.bounding_box()
    return b and {k: round(v, 1) for k, v in b.items()}


def centre(b):
    return b and [round(b["x"] + b["width"] / 2, 1), round(b["y"] + b["height"] / 2, 1)]


def shot(page, name: str, caption: str, highlight=None, mouse=None, kind="hold", **extra):
    safe = "".join(c if c.isalnum() else "_" for c in name.lower()).strip("_")
    path = OUT / f"{len(steps):02d}_{safe}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=path)
    steps.append({"file": path.name, "caption": caption, "highlight": highlight, "mouse": mouse,
                  "kind": kind, **extra})


def pick(page, search: str, label: str, part: str):
    """Filter the available list, select one permission, move it across: 3 frames."""
    field = page.locator("#id_permissions_input")
    field.fill("")
    field.type(search, delay=60)
    page.wait_for_timeout(250)
    option = page.locator("#id_permissions_from option", has_text=label).first
    shot(page, f"filter_{search}", f"Search \"{search}\"", box(page.locator("#id_permissions_from")),
         centre(box(field)), "type", part=part)
    option.click()
    shot(page, f"select_{label}", label, box(option), centre(box(option)), "click", part=part)
    add = page.locator("#id_permissions_add_link, #id_permissions_add").first
    add.click()
    page.wait_for_timeout(250)
    chosen = page.locator("#id_permissions_to option", has_text=label).first
    shot(page, f"added_{label}", f"+ {label}", box(chosen), centre(box(add)), "click", part=part,
         chosen=page.locator("#id_permissions_to option").count())


def sign_in_web(page, role: str):
    page.context.clear_cookies()
    page.goto(WEB + "/login")
    page.evaluate("localStorage.clear()")
    page.goto(WEB + "/login")
    page.fill("#phoneNumber", ACC[role])
    page.fill("#password", ACC["password"])
    page.click("button[type=submit]")
    page.wait_for_url(WEB + "/")
    page.wait_for_timeout(1500)
    for g in GROUPS:
        loc = page.locator("[data-sidebar]").get_by_text(g, exact=True)
        if loc.count():
            loc.first.click()
            page.wait_for_timeout(250)
    page.mouse.move(1300, 850)
    page.wait_for_timeout(400)


password = secrets.token_urlsafe(18)
now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
db("DELETE FROM auth_user WHERE username = ?", (USER,))
db("INSERT INTO auth_user (password, last_login, is_superuser, username, first_name, last_name, email, "
   "is_staff, is_active, date_joined) VALUES (?, NULL, 1, ?, '', '', '', 1, 1, ?)",
   (django_hash(password), USER, now))
roles_before = {r for (r,) in db("SELECT id FROM authentication_role")}
try:
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=SCALE)

        # the Cook before anything changes
        sign_in_web(page, "cook")
        shot(page, "cook_before", "Cook today: no Order section",
             box(page.locator("[data-sidebar='sidebar']").first), part="web_before")

        # admin login
        page.goto(ADMIN + "login/")
        page.fill("#id_username", USER)
        page.fill("#id_password", password)
        page.click("input[type=submit]")
        page.wait_for_url(ADMIN)

        # 1. a new role
        page.goto(ADMIN + "authentication/role/")
        toggle = page.locator("#toggle-nav-sidebar")
        if toggle.count() and page.locator("#nav-sidebar").is_visible():
            toggle.click()                       # hide the admin's side menu for cleaner footage
            page.wait_for_timeout(300)
        page.mouse.move(1300, 850)
        add_btn = page.locator(".object-tools a.addlink").first
        shot(page, "roles_list", "Roles are rows in the database", box(page.locator("#result_list")),
             centre(box(add_btn)), part="create")
        add_btn.click()
        page.wait_for_selector("#id_employee_type")
        page.wait_for_timeout(400)
        shot(page, "add_form", "Add role", box(page.locator("#content-main")), part="create")
        page.select_option("#id_employee_type", label=NEW_ROLE_TYPE)
        shot(page, "type", "Pick a type", box(page.locator("#id_employee_type")),
             centre(box(page.locator("#id_employee_type"))), "click", part="create")
        for search, label in NEW_ROLE_PERMISSIONS:
            pick(page, search, label, "create")
        save = page.locator("input[name=_save]")
        shot(page, "before_save", "Save", box(save), centre(box(save)), "click", part="create")
        save.click()
        page.wait_for_url(ADMIN + "authentication/role/")
        page.wait_for_timeout(400)
        new_ids = {r for (r,) in db("SELECT id FROM authentication_role")} - roles_before
        new_row = page.locator(f"#result_list a[href*='/role/{next(iter(new_ids))}/']").locator("xpath=ancestor::tr")
        shot(page, "saved", f"New role saved with {len(NEW_ROLE_PERMISSIONS)} permissions",
             box(new_row), part="create")

        # 2. change the Cook, live
        page.goto(ADMIN + f"authentication/role/{COOK_ROLE}/change/")
        page.wait_for_selector("#id_permissions_input")
        page.wait_for_timeout(400)
        shot(page, "cook_role", "Open the Cook role", box(page.locator("#content-main")), part="edit")
        pick(page, "menu", "menu item: read", "edit")
        save = page.locator("input[name=_save]")
        save.click()
        page.wait_for_url(ADMIN + "authentication/role/")
        page.wait_for_timeout(400)
        cook_row = page.locator(f"#result_list a[href*='/role/{COOK_ROLE}/']").locator("xpath=ancestor::tr")
        shot(page, "cook_saved", "Saved: no deploy, no restart", box(cook_row), part="edit")

        # 3. the Cook signs in again
        sign_in_web(page, "cook")
        order = page.locator("[data-sidebar]").get_by_text("Order", exact=True).first
        menu = page.locator("[data-sidebar]").get_by_text("Menu", exact=True).first
        if not menu.is_visible():
            order.click()
            menu.wait_for(state="visible")
            page.mouse.move(1300, 850)
            page.wait_for_timeout(400)
        hb = box(order)
        mb = box(menu)
        both = {"x": min(hb["x"], mb["x"]) - 8, "y": hb["y"] - 6, "width": max(hb["width"], mb["width"]) + 16,
                "height": mb["y"] + mb["height"] - hb["y"] + 12}
        shot(page, "cook_after", "The Cook's app now has a Menu section", both, part="web_after")
        menu.click()
        page.wait_for_timeout(1800)
        shot(page, "cook_menu", "...and the live menu opens", None, part="web_after")
        browser.close()
finally:
    for rid in {r for (r,) in db("SELECT id FROM authentication_role")} - roles_before:
        db("DELETE FROM authentication_role_permissions WHERE role_id = ?", (rid,))
        db("DELETE FROM authentication_role WHERE id = ?", (rid,))
    db("DELETE FROM authentication_role_permissions WHERE role_id = ? AND permission_id = ?", (COOK_ROLE, MENU_READ))
    db("DELETE FROM django_admin_log WHERE user_id IN (SELECT id FROM auth_user WHERE username = ?)", (USER,))
    db("DELETE FROM django_session")
    db("DELETE FROM auth_user WHERE username = ?", (USER,))

(OUT / "admin_rbac.json").write_text(json.dumps({"scale": SCALE, "viewport": [1440, 900], "steps": steps}, indent=1))
print(len(steps), "frames ->", OUT / "admin_rbac.json")
