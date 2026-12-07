"""Draw docs/images/rbac-matrix.svg: the real permission matrix, role by role.

Rows are roles, columns are the 25 features, and each cell holds four squares
(Create, Read, Update, Delete) lit when the role has that Permission row.
Employee roles come from the local database (read-only); the owner's matrix
comes from UserHelper.get_owner_permissions(). Page and AI-tool counts are the
measured values from the frontend sidebar and the MCP test suite.

    backend/.venv/Scripts/python docs/tools/make_rbac_matrix.py
"""

from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
OUT = ROOT / "docs/images/rbac-matrix.svg"

READ, UPDATE, DELETE, CREATE = 1, 2, 3, 4
ACTIONS = [(CREATE, "C"), (READ, "R"), (UPDATE, "U"), (DELETE, "D")]

GROUPS = [
    ("Inventory", [(2, "QR code"), (3, "raw material"), (5, "stock")]),
    ("Restaurant", [(4, "branch"), (7, "shift"), (8, "staff needs"), (17, "pay rate"),
                    (18, "machine"), (19, "machine reading")]),
    ("Scheduling", [(9, "branch schedule"), (10, "employee schedule"), (6, "availability"),
                    (11, "available staff"), (12, "punch in/out"), (14, "cancel request"),
                    (15, "cancel inbox"), (16, "schedule request"), (13, "employee"),
                    (24, "earnings")]),
    ("Orders", [(20, "menu item"), (25, "menu import"), (21, "customer order"),
                (23, "order history"), (22, "prediction")]),
    ("Account", [(1, "profile")]),
]
ROLES = [  # (label, employee_type or None for owner, colour)
    ("Owner", None, "#f97316"),
    ("Manager", 1, "#14b8a6"),
    ("Supervisor", 2, "#38bdf8"),
    ("Cashier", 4, "#a78bfa"),
    ("Cook", 3, "#fbbf24"),
]
PAGES = {"Owner": 12, "Manager": 12, "Supervisor": 6, "Cashier": 8, "Cook": 6}
AI_TOOLS = {"Owner": 58, "Manager": 65, "Supervisor": 27, "Cashier": 31, "Cook": 26}
GRANT = ("Cook", 20, READ)  # the live change shown in the README

FONT = "Segoe UI, Inter, system-ui, -apple-system, Helvetica, Arial, sans-serif"
MONO = "Cascadia Mono, Consolas, SFMono-Regular, Menlo, monospace"
TEXT, MUTED, DIM, CARD, EMPTY = "#e6edf7", "#b4c0d3", "#8593ab", "#172135", "#223049"


def load_matrix() -> dict[str, set[tuple[int, int]]]:
    con = sqlite3.connect(f"file:{BACKEND / 'db.sqlite3'}?mode=ro", uri=True)
    rows = con.execute(
        "SELECT r.employee_type, p.functionality, p.type FROM authentication_role r "
        "JOIN authentication_role_permissions rp ON rp.role_id = r.id "
        "JOIN authentication_permission p ON p.id = rp.permission_id").fetchall()
    con.close()
    sys.path.insert(0, str(BACKEND))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "InventoryCore.settings")
    import django
    django.setup()
    from user_manager.helper import UserHelper

    owner = {(f, t) for f, ts in UserHelper.get_owner_permissions().items() for t in ts}
    matrix = {"Owner": owner}
    for label, etype, _ in ROLES[1:]:
        matrix[label] = {(f, t) for e, f, t in rows if e == etype}
    matrix["Cook"].discard(GRANT[1:])  # drawn as the pending grant
    return matrix


def text(x, y, s, size=13, fill=TEXT, weight=400, anchor="start", family=FONT, extra=""):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}" font-family="{family}"{extra}>{escape(s)}</text>')


def build(matrix: dict[str, set[tuple[int, int]]]) -> str:
    W = 1360
    left, top = 150, 296          # matrix origin
    cell, gap, group_gap = 27, 4, 12
    row_h = 58
    sq = 10                       # one action square

    cols, x = [], left
    group_spans = []
    for g, feats in GROUPS:
        start = x
        for fid, name in feats:
            cols.append((fid, name, x))
            x += cell + gap
        group_spans.append((g, start, x - gap))
        x += group_gap
    matrix_right = x - group_gap
    bars_x = matrix_right + 34
    H = top + row_h * len(ROLES) + 150

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
           f'font-family="{FONT}" role="img" aria-labelledby="t d">',
           '<title id="t">StockPilot dynamic RBAC permission matrix</title>',
           '<desc id="d">Five roles by 25 features. Each cell shows which of create, read, update and delete '
           'the role may do. The same matrix drives the API checks, the web app sidebar and the AI tool list.</desc>',
           '<defs><linearGradient id="bg" x1="0" y1="0" x2="0.35" y2="1"><stop offset="0" stop-color="#0b1220"/>'
           '<stop offset="1" stop-color="#111827"/></linearGradient>'
           '<filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="5"/></filter>'
           '</defs>',
           f'<rect width="{W}" height="{H}" rx="18" fill="url(#bg)"/>']

    # heading
    out.append(text(40, 52, "DYNAMIC RBAC", 13, "#fbbf24", 700, extra=' letter-spacing="2"'))
    out.append(text(40, 86, "Permissions are data, not code", 28, TEXT, 700))
    rules = sum(len(f) for _, f in GROUPS) * 4
    out.append(text(40, 114, f"Every role is a set of Permission(feature, action) rows: {len(cols)} features × 4 actions "
                    f"= {rules} switches per role, edited live with no deploy.", 14.5, MUTED))
    out.append(text(40, 136, "One matrix drives all three: the API's checks, the web app's sidebar and the AI's tool list.",
                    14.5, MUTED))

    # legend
    lx = W - 300
    for i, (_, a) in enumerate(ACTIONS):
        out.append(f'<rect x="{lx + i * 15}" y="40" width="{sq}" height="{sq}" rx="2" fill="#94a3b8"/>')
    out.append(text(lx + 64, 49.5, "Create · Read · Update · Delete", 12.5, MUTED))
    out.append(f'<rect x="{lx}" y="60" width="{sq}" height="{sq}" rx="2" fill="none" stroke="#fbbf24" '
               f'stroke-width="1.6" stroke-dasharray="2.5 2"/>')
    out.append(text(lx + 18, 69.5, "one row granted live (see below)", 12.5, MUTED))

    # group headers + feature labels
    for g, x0, x1 in group_spans:
        out.append(f'<line x1="{x0}" y1="{top - 92}" x2="{x1}" y2="{top - 92}" stroke="#334155" stroke-width="1.5"/>')
        out.append(text((x0 + x1) / 2, top - 100, g.upper(), 11, DIM, 700, "middle", extra=' letter-spacing="1.2"'))
    for fid, name, cx in cols:
        px, py = cx + cell / 2 + 4, top - 10
        out.append(text(px, py, name, 11.5, MUTED, 400, "start",
                        extra=f' transform="rotate(-52 {px:.1f} {py:.1f})"'))

    # bars header
    out.append(text(bars_x, top - 100, "WHAT EACH ROLE GETS", 11, DIM, 700, extra=' letter-spacing="1.2"'))
    out.append(f'<line x1="{bars_x}" y1="{top - 92}" x2="{W - 40}" y2="{top - 92}" stroke="#334155" stroke-width="1.5"/>')
    out.append(text(bars_x, top - 18, "web pages", 12, MUTED))
    out.append(text(bars_x + 100, top - 18, "AI tools (MCP)", 12, MUTED))

    bar_max_w = W - 40 - (bars_x + 100) - 40
    for r, (label, _, colour) in enumerate(ROLES):
        y = top + r * row_h
        if r % 2 == 0:
            out.append(f'<rect x="28" y="{y - 6}" width="{W - 56}" height="{row_h}" rx="10" fill="#ffffff" fill-opacity="0.025"/>')
        out.append(f'<circle cx="46" cy="{y + row_h / 2 - 6}" r="6" fill="{colour}"/>')
        out.append(text(60, y + row_h / 2 - 1, label, 16, TEXT, 600))
        perms = matrix[label]
        for fid, _, cx in cols:
            cy = y + (row_h - 12 - cell) / 2
            out.append(f'<rect x="{cx}" y="{cy:.1f}" width="{cell}" height="{cell}" rx="5" fill="{CARD}"/>')
            for i, (t, _) in enumerate(ACTIONS):
                sx = cx + 2.5 + (i % 2) * (sq + 2)
                sy = cy + 2.5 + (i // 2) * (sq + 2)
                on = (fid, t) in perms
                is_grant = (label, fid, t) == GRANT
                if is_grant:
                    out.append(f'<rect x="{sx - 3}" y="{sy - 3}" width="{sq + 6}" height="{sq + 6}" rx="3" '
                               f'fill="#fbbf24" opacity="0.55" filter="url(#glow)"/>')
                    out.append(f'<rect x="{sx}" y="{sy}" width="{sq}" height="{sq}" rx="2" fill="none" '
                               f'stroke="#fbbf24" stroke-width="1.6" stroke-dasharray="2.5 2"/>')
                else:
                    out.append(f'<rect x="{sx}" y="{sy}" width="{sq}" height="{sq}" rx="2" '
                               f'fill="{colour if on else EMPTY}"/>')
        # pages and tools
        by = y + row_h / 2 - 6
        out.append(text(bars_x + 8, by + 6, str(PAGES[label]), 17, TEXT, 700))
        out.append(text(bars_x + 34, by + 6, "pages", 12, DIM))
        w = bar_max_w * AI_TOOLS[label] / max(AI_TOOLS.values())
        bx = bars_x + 100
        out.append(f'<rect x="{bx}" y="{by - 8}" width="{bar_max_w}" height="16" rx="8" fill="{CARD}"/>')
        out.append(f'<rect x="{bx}" y="{by - 8}" width="{w:.1f}" height="16" rx="8" fill="{colour}" fill-opacity="0.9"/>')
        out.append(text(bx + w + 8, by + 5, str(AI_TOOLS[label]), 14, TEXT, 700))

    # the live grant callout
    gfid = GRANT[1]
    gx = next(cx for fid, _, cx in cols if fid == gfid)
    gy = top + 4 * row_h + (row_h - 12 - cell) / 2 + cell
    cy = top + row_h * len(ROLES) + 34
    out.append(f'<path d="M{gx + 18} {gy + 4} V{cy - 4}" stroke="#fbbf24" stroke-width="1.6" stroke-dasharray="4 3" fill="none"/>')
    box_w, box_x = 860, 40
    out.append(f'<rect x="{box_x}" y="{cy}" width="{box_w}" height="78" rx="12" fill="#231b0d" stroke="#f59e0b" stroke-opacity="0.6"/>')
    out.append(text(box_x + 20, cy + 30, "Grant Cook  menu item: read", 16, "#fde68a", 700))
    out.append(text(box_x + 20, cy + 56, "one new row  →  the web app shows a Menu page  ·  the API allows reading the menu  ·  "
                    "the AI gains list_menu (26 → 27 tools)", 13.5, "#e9dcc0"))
    ox = box_x + box_w + 24
    out.append(f'<rect x="{ox}" y="{cy}" width="{W - 40 - ox}" height="78" rx="12" fill="{CARD}"/>')
    out.append(text(ox + 18, cy + 30, "HTTP method → action", 13, DIM, 700))
    out.append(text(ox + 18, cy + 56, "POST C · GET R · PUT/PATCH U · DELETE D", 13, MUTED, 400, family=MONO))
    out.append("</svg>")
    return "\n".join(out)


if __name__ == "__main__":
    OUT.write_text(build(load_matrix()) + "\n", encoding="utf-8")
    print(OUT.relative_to(ROOT), f"{OUT.stat().st_size / 1024:.0f} KB")
