"""Raw screenshots for the README gallery (read-only: never changes data).

Needs the demo stack running (API :8766, web :5180). Run from anywhere:

    py -3.11 docs/tools/capture_gallery.py            # everything
    py -3.11 docs/tools/capture_gallery.py --only owner-sales-prediction mcp-sign-in

Writes 2x PNGs into build/gallery/raw/. The MCP sign-in page is captured by starting
the MCP server in HTTP mode on :9100 and stopping it again afterwards.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
WEB = "http://127.0.0.1:5180"
RAW = ROOT / "build/gallery/raw"
ACC = json.loads((ROOT / "backend/devtools/.demo_accounts.json").read_text())
GROUPS = ["Inventory", "Scheduling", "Machines", "Prediction", "Order"]
MCP_PORT = 9100
MCP_URL = f"http://127.0.0.1:{MCP_PORT}"

# name, role, (group, item) or None for Dashboard, dark?
SHOTS = [
    ("owner-current-products", "owner", ("Inventory", "Current Products"), False),
    ("owner-branch-schedule", "owner", ("Scheduling", "Branch Schedule"), False),
    ("owner-order-prediction", "owner", ("Prediction", "Order Prediction"), False),
    ("owner-sales-prediction", "owner", ("Prediction", "Sales Prediction"), False),
    ("owner-machine-condition", "owner", ("Machines", "Machine Condition"), False),
    ("owner-stages-dark", "owner", ("Inventory", "Stages"), True),
    ("owner-sales-prediction-dark", "owner", ("Prediction", "Sales Prediction"), True),
    ("manager-shifts", "manager", ("Scheduling", "Shifts"), False),
    ("manager-stages", "manager", ("Inventory", "Stages"), False),
    ("supervisor-my-schedule", "supervisor", ("Scheduling", "My Schedule"), False),
    ("supervisor-availability", "supervisor", ("Scheduling", "Availability"), False),
    ("cashier-menu", "cashier", ("Order", "Menu"), False),
]


# Shots that need a different day than "today" (the demo data only has schedules for yesterday).
BACK_DAYS = {"owner-branch-schedule": 1, "supervisor-my-schedule": 1}
# The app's Dashboard page is still a placeholder, so it isn't captured.
# Note: owner-machine-condition uses All Machines because Machine Condition has no data in the demo DB.


def wait_ready(page):
    """Wait until spinners, 'Loading...' labels and toasts are gone."""
    for _ in range(60):
        busy = page.locator(".animate-spin, [class*=skeleton], [class*=Skeleton]").locator("visible=true").count()
        busy += page.get_by_text("Loading...").locator("visible=true").count()
        busy += page.locator("[data-state=open][role=status], li[role=status], [data-radix-toast-viewport] li").count()
        if not busy:
            break
        page.wait_for_timeout(500)
    page.wait_for_timeout(800)


def settle(page, pause=1800):
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    page.wait_for_timeout(pause)


def sign_in(page, role):
    page.context.clear_cookies()
    page.goto(WEB + "/login")
    page.evaluate("localStorage.clear()")
    page.goto(WEB + "/login")
    page.fill("#phoneNumber", ACC[role])
    page.fill("#password", ACC["password"])
    page.click("button[type=submit]")
    page.wait_for_url(WEB + "/")
    settle(page)


def sidebar_items(page):
    loc = page.locator("[data-sidebar='menu-sub-button'], [data-sidebar='menu-button']")
    return [t.strip() for t in loc.all_inner_texts() if t.strip()]


def open_item(page, group, item):
    side = page.locator("[data-sidebar]")
    target = side.get_by_text(re.compile(r"^\s*" + r"\s+".join(map(re.escape, item.split())) + r"\s*$", re.I)).locator("visible=true").first
    # The group may be open or closed (the sidebar re-renders after permissions load),
    # so toggle it until the item is actually clickable.
    for _ in range(5):
        if target.count() and target.is_visible():
            try:
                target.click(timeout=3000)
                break
            except Exception:
                pass
        else:
            side.get_by_text(group, exact=True).first.click()
        page.wait_for_timeout(600)
    else:
        raise RuntimeError(f"could not open {group} > {item}")
    settle(page)


def set_theme(page, theme):
    # header toggle (sun/moon) opens a Light/Dark/System menu
    page.locator("header button, [data-slot='dropdown-menu-trigger']").filter(has=page.locator("svg")).last.click()
    page.get_by_role("menuitem", name=theme).click()
    page.wait_for_timeout(500)


def dismiss(page):
    page.keyboard.press("Escape")
    page.evaluate("document.activeElement && document.activeElement.blur()")  # no focus ring on the sidebar item
    page.mouse.move(1000, 880)
    page.wait_for_timeout(400)


def shot(page, name):
    RAW.mkdir(parents=True, exist_ok=True)
    dismiss(page)
    page.wait_for_timeout(600)
    page.screenshot(path=RAW / f"{name}.png")
    print("saved", name)


def capture_app(p, wanted):
    browser = p.chromium.launch(channel="msedge")
    seen = {}
    by_role = {}
    for s in SHOTS:
        by_role.setdefault(s[1], []).append(s)
    for role, shots in by_role.items():
        shots = [s for s in shots if not wanted or s[0] in wanted]
        if not shots:
            continue
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        page = ctx.new_page()
        sign_in(page, role)
        # record what the role's sidebar offers (expand every group)
        for g in GROUPS:
            t = page.locator("[data-sidebar]").get_by_text(g, exact=True)
            if t.count():
                t.first.click()
                page.wait_for_timeout(200)
        seen[role] = sidebar_items(page)
        for g in GROUPS:  # collapse again so open_item toggles predictably
            t = page.locator("[data-sidebar]").get_by_text(g, exact=True)
            if t.count():
                t.first.click()
                page.wait_for_timeout(150)
        for name, _, nav, dark in shots:
            if dark:
                set_theme(page, "Dark")
            if nav is None:
                page.locator("[data-sidebar]").get_by_text("Dashboard", exact=True).first.click()
                settle(page)
            else:
                open_item(page, *nav)
            for _ in range(BACK_DAYS.get(name, 0)):
                page.locator("svg.lucide-chevron-left").locator("visible=true").last.click()
                settle(page, 1200)
            wait_ready(page)
            shot(page, name)
            if dark:
                set_theme(page, "Light")
        ctx.close()
    browser.close()
    print("sidebar entries per role:", json.dumps(seen, indent=1))


def capture_mcp(p, wanted):
    if wanted and not any(w.startswith("mcp-") for w in wanted):
        return
    env = dict(os.environ,
               STOCKPILOT_MCP_BACKEND_URL="http://127.0.0.1:8766",
               STOCKPILOT_MCP_PORT=str(MCP_PORT),
               STOCKPILOT_MCP_PUBLIC_URL=MCP_URL,
               STOCKPILOT_MCP_DB_PATH=str(ROOT / "build/gallery/mcp.sqlite3"))
    (ROOT / "build/gallery").mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(["uv", "run", "stockpilot-mcp"], cwd=ROOT / "mcp_server", env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, shell=(os.name == "nt"))
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(MCP_URL + "/.well-known/oauth-authorization-server", timeout=2)
                break
            except urllib.error.HTTPError:
                break
            except Exception:
                time.sleep(1)
        else:
            raise RuntimeError("MCP server did not start")
        req = urllib.request.Request(MCP_URL + "/register", method="POST",
                                     headers={"Content-Type": "application/json"},
                                     data=json.dumps({"client_name": "Claude",
                                                      "redirect_uris": ["http://localhost:53682/callback"],
                                                      "grant_types": ["authorization_code", "refresh_token"],
                                                      "response_types": ["code"],
                                                      "token_endpoint_auth_method": "none"}).encode())
        client_id = json.load(urllib.request.urlopen(req))["client_id"]
        verifier = secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        url = MCP_URL + "/authorize?" + urllib.parse.urlencode({
            "response_type": "code", "client_id": client_id,
            "redirect_uri": "http://localhost:53682/callback", "code_challenge": challenge,
            "code_challenge_method": "S256", "state": "x", "scope": "stockpilot",
            "resource": MCP_URL + "/mcp"})
        browser = p.chromium.launch(channel="msedge")
        for scheme in ("light", "dark"):
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2,
                                      color_scheme=scheme)
            page = ctx.new_page()
            page.emulate_media(color_scheme=scheme)
            page.goto(url)
            settle(page, 800)
            shot(page, "mcp-sign-in" + ("" if scheme == "light" else "-dark"))
            ctx.close()
        browser.close()
    finally:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        else:
            proc.terminate()
        print("MCP server stopped")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=[])
    a = ap.parse_args()
    with sync_playwright() as pw:
        capture_app(pw, set(a.only))
        capture_mcp(pw, set(a.only))

