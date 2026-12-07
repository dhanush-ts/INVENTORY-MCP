# Generates docs/images/architecture.svg (pure SVG). Run: py -3.11 docs/tools/make_architecture.py
import json, math, os
from xml.sax.saxutils import escape

W = 1200
out, fits = [], []
FONT = "Segoe UI, Inter, system-ui, -apple-system, Helvetica, Arial, sans-serif"
MONO = "Cascadia Mono, Consolas, SFMono-Regular, Menlo, monospace"
TXT, SUB, MUTED = "#e6edf7", "#b4c0d3", "#8593ab"
TEAL, TEAL_D, TEAL_L = "#14b8a6", "#0f766e", "#5eead4"
AMBER, AMBER_L, ORANGE = "#f59e0b", "#fbbf24", "#f97316"
SLATE = "#94a3b8"

def add(s): out.append(s)

def text(x, y, s, size=15, fill=SUB, weight=None, anchor=None, family=None, ls=None, fit=None, raw=False):
    a = f'x="{x}" y="{y}" font-size="{size}" fill="{fill}"'
    if weight: a += f' font-weight="{weight}"'
    if anchor: a += f' text-anchor="{anchor}"'
    if family: a += f' font-family="{family}"'
    if ls: a += f' letter-spacing="{ls}"'
    add(f'<text {a}>{s if raw else escape(s)}</text>')
    fits.append(fit)

def rect(x, y, w, h, fill, stroke=None, sw=1.2, rx=10, dash=None, extra=""):
    a = f'x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"'
    if stroke: a += f' stroke="{stroke}" stroke-width="{sw}"'
    if dash: a += f' stroke-dasharray="{dash}"'
    add(f'<rect {a} {extra}/>')

ICONS = {
 "browser": '<rect x="2" y="4" width="20" height="16" rx="3"/><path d="M2 9.5h20"/><path d="M5.5 6.8h.1M8.5 6.8h.1"/>',
 "chat": '<path d="M4 4h16a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-9l-5 4v-4H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z"/><path d="M7.5 10.5h.1M12 10.5h.1M16.5 10.5h.1"/>',
 "shield": '<path d="M12 2l8 3v6c0 5-3.4 9.3-8 11-4.6-1.7-8-6-8-11V5z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>',
 "key": '<circle cx="8" cy="15.5" r="4.5"/><path d="M11.3 12.2L20 3.5M16.5 7l3 3M13.8 9.7l2.2 2.2"/>',
 "database": '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
 "bell": '<path d="M6 17v-6a6 6 0 0 1 12 0v6l2 2H4z"/><path d="M10 21.5a2.2 2.2 0 0 0 4 0"/>',
 "sparkle": '<path d="M11 3l2.1 6.4L19.5 11.5l-6.4 2.1L11 20l-2.1-6.4L2.5 11.5l6.4-2.1z"/><path d="M19.5 2.5v4M17.5 4.5h4"/>',
 "terminal": '<rect x="2" y="4" width="20" height="16" rx="3"/><path d="M6 9.5l3 2.5-3 2.5M12 15h5.5"/>',
 "globe": '<circle cx="12" cy="12" r="9.5"/><ellipse cx="12" cy="12" rx="4" ry="9.5"/><path d="M2.5 12h19"/>',
 "grid": '<rect x="3" y="3" width="7.5" height="7.5" rx="1.5"/><rect x="13.5" y="3" width="7.5" height="7.5" rx="1.5"/><rect x="3" y="13.5" width="7.5" height="7.5" rx="1.5"/><rect x="13.5" y="13.5" width="7.5" height="7.5" rx="1.5"/>',
 "layers": '<path d="M12 3l9.5 5-9.5 5-9.5-5z"/><path d="M2.5 12.5l9.5 5 9.5-5"/><path d="M2.5 16.5l9.5 5 9.5-5"/>',
 "lock": '<rect x="4.5" y="11" width="15" height="10.5" rx="2"/><path d="M8 11V7.5a4 4 0 0 1 8 0V11"/><path d="M12 15v2.5"/>',
 "tenant": '<path d="M4 21.5V6l8-3.5v19"/><path d="M12 9l8 2.5v10"/><path d="M2 21.5h20"/><path d="M7.5 9.5v.1M7.5 13.5v.1M7.5 17.5v.1M16 14.5v.1M16 18v.1"/>',
 "folder": '<path d="M2.5 6.5a2 2 0 0 1 2-2h4.5l2.5 3h8a2 2 0 0 1 2 2v8.500000000000000a2 2 0 0 1-2 2h-15a2 2 0 0 1-2-2z"/>',
 "server": '<rect x="3" y="3.5" width="18" height="7" rx="2"/><rect x="3" y="13.5" width="18" height="7" rx="2"/><path d="M7 7h.1M7 17h.1M11 7h6M11 17h6"/>',
 "box": '<path d="M3 7.5l9-5 9 5v9l-9 5-9-5z"/><path d="M3 7.5l9 5 9-5M12 12.5v9"/>',
 "calendar": '<rect x="3" y="5" width="18" height="16" rx="2.5"/><path d="M3 10h18M8 2.5v4.500000000000000M16 2.5v4.5"/><path d="M8 14.5h.1M12 14.5h.1M16 14.5h.1"/>',
 "store": '<path d="M4 10.5V21h16V10.5"/><path d="M2.5 10.500000000000000l2-7h15l2 7z"/><path d="M9.5 21v-6h5v6"/>',
 "receipt": '<path d="M6 2.5h12v19l-3-2-3 2-3-2-3 2z"/><path d="M9.5 8h5M9.5 12h5"/>',
 "users": '<circle cx="9" cy="8" r="3.6"/><path d="M2.5 20.5c0-3.600000000000000 2.900000000000000-6 6.5-6s6.5 2.4 6.5 6"/><circle cx="17.5" cy="9" r="2.6"/><path d="M17.5 14.5c2.5 0 4.2 1.800000000000000 4.2 4.5"/>',
}
def gear():
    p = '<circle cx="12" cy="12" r="3.2"/><circle cx="12" cy="12" r="7"/>'
    d = ""
    for i in range(8):
        a = math.pi * i / 4
        d += f"M{12+7*math.cos(a):.2f} {12+7*math.sin(a):.2f}L{12+10.2*math.cos(a):.2f} {12+10.2*math.sin(a):.2f}"
    return p + f'<path d="{d}"/>'
ICONS["gear"] = gear()

def icon(name, x, y, color, size=22, sw=1.8):
    s = size / 24
    add(f'<g transform="translate({x} {y}) scale({s:.4f})" fill="none" stroke="{color}" stroke-width="{sw/s:.2f}" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</g>')

CARD = dict(fill="#172135", stroke="#2e3d5a")
MCPC = dict(fill="#0a1d24", stroke="#1f6f6b")

def block(x, y, w, h, title, lines, ic=None, fill="#172135", stroke="#2e3d5a", sw=1.2, dash=None,
          tcol=TXT, icol=SLATE, lcol=SUB):
    rect(x, y, w, h, fill, stroke, sw, 10, dash)
    tx = x + 16
    if ic:
        icon(ic, x + 14, y + 11, icol)
        tx = x + 46
    fit = (x + 10, x + w - 10)
    text(tx, y + 28, title, 17, tcol, 600, fit=fit)
    for i, l in enumerate(lines):
        raw = isinstance(l, tuple)
        text(x + 16, y + 52 + 21 * i, l[0] if raw else l, 15, lcol, fit=fit, raw=raw)

def lane(y, h, label, fill="#ffffff", op=0.028, stroke="#243049", lcol=MUTED):
    add(f'<rect x="24" y="{y}" width="{W-48}" height="{h}" rx="16" fill="{fill}" fill-opacity="{op}" stroke="{stroke}" stroke-width="1"/>')
    text(48, y + 27, label, 15, lcol, 700, ls="2.2")

def pill(cx, cy, label, color, tcol=None, w=None):
    w = w or int(len(label) * 7.7 + 30)
    rect(cx - w / 2, cy - 14, w, 28, "#0b1220", color, 1.2, 14)
    text(cx, cy + 5, label, 15, tcol or TXT, 500, "middle", fit=(cx - w / 2 + 6, cx + w / 2 - 6))

def arrow(x, y1, y2, color, mk, dash=None, sw=2):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    end = y2 - 2 if y2 > y1 else y2 + 2
    add(f'<path d="M{x} {y1}V{end}" fill="none" stroke="{color}" stroke-width="{sw}"{d} marker-end="url(#ah-{mk})"/>')

# ------------------------------------------------------------------ layout
L1 = 96;  C1 = L1 + 40; C1H = 92; L1H = 40 + C1H + 16           # clients
L2 = L1 + L1H + 64                                              # mcp lane
MC = L2 + 16                                                    # mcp container top
RA = MC + 58; RAH = 90
RB = RA + RAH + 12; RBH = 112
RC = RB + RBH + 12; RCH = 104
MCB = RC + RCH + 16                                             # container bottom
L2H = MCB + 16 - L2
L3 = L2 + L2H + 68
R1 = L3 + 52; R1H = 110
DM = R1 + R1H + 30                                              # "domain modules" label baseline
R2 = DM + 12; R2H = 110
L3H = R2 + R2H + 18 - L3
L4 = L3 + L3H + 64
C4 = L4 + 40; C4H = 82; L4H = 40 + C4H + 16
H = L4 + L4H + 28

add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}" role="img" aria-labelledby="t d">')
add('<title id="t">StockPilot architecture</title>')
add('<desc id="d">Clients (web app and AI assistants) reach the Django REST API directly or through the StockPilot MCP server, which calls the API as the signed-in user. The API uses dynamic RBAC and tenant scoping over a SQLite database, with optional Firebase Cloud Messaging and Google Gemini integrations.</desc>')
add('<defs>')
add('<linearGradient id="bg" x1="0" y1="0" x2="0.35" y2="1"><stop offset="0" stop-color="#0b1220"/><stop offset="1" stop-color="#111827"/></linearGradient>')
add('<linearGradient id="mcp" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#103a3d"/><stop offset="1" stop-color="#0c262c"/></linearGradient>')
add('<linearGradient id="rbac" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#33260c"/><stop offset="1" stop-color="#231b0d"/></linearGradient>')
add('<filter id="glow" x="-10%" y="-15%" width="120%" height="130%"><feGaussianBlur stdDeviation="14"/></filter>')
for n, c in (("slate", SLATE), ("teal", TEAL_L), ("amber", AMBER), ("orange", ORANGE)):
    add(f'<marker id="ah-{n}" markerWidth="12" markerHeight="12" refX="9" refY="6" orient="auto" markerUnits="userSpaceOnUse"><path d="M1.500000000000000 1.5L10.5 6L1.5 10.5z" fill="{c}"/></marker>')
add('</defs>')
add(f'<rect width="{W}" height="{H}" fill="url(#bg)"/>')

# header
text(48, 50, "StockPilot", 28, TXT, 700)
text(48, 76, "Multi-tenant restaurant inventory and workforce platform", 16, SUB)
rect(790, 39, 16, 16, TEAL, rx=4);  text(814, 53, "MCP layer", 15, SUB)
rect(906, 39, 16, 16, AMBER, rx=4); text(930, 53, "Dynamic RBAC", 15, SUB)
add(f'<path d="M1050 47h30" stroke="{SLATE}" stroke-width="2" stroke-dasharray="6 5"/>'); text(1090, 53, "optional", 15, SUB)

# ---------------- lane 1: clients
lane(L1, L1H, "CLIENTS")
text(340, L1 + 27, "AI ASSISTANTS", 15, MUTED, 700, ls="2.2")
block(48, C1, 260, C1H, "StockPilot web app", ["React + Vite · sidebar built", "from the permission matrix"], "browser", icol=ORANGE)
add(f'<path d="M48 {C1+12}v{C1H-24}" stroke="{ORANGE}" stroke-width="3" stroke-linecap="round"/>')
block(340, C1, 260, C1H, "Claude Desktop", ["Runs locally", "stdio transport"], "chat", icol=TEAL_L)
block(632, C1, 520, C1H, "ChatGPT · Claude connectors · Cursor", ["Remote clients", "Streamable HTTP transport"], "globe", icol=TEAL_L)

# ---------------- lane 2: MCP
lane(L2, L2H, "MCP LAYER", fill=TEAL, op=0.05, stroke=TEAL_D, lcol=TEAL_L)
MX, MW = 228, 924
rect(MX, MC, MW, MCB - MC, TEAL, rx=16, extra='filter="url(#glow)" opacity="0.38"')
rect(MX, MC, MW, MCB - MC, "url(#mcp)", TEAL, 2, 16)
icon("gear", MX + 18, MC + 16, TEAL_L, 26)
text(MX + 54, MC + 37, f'<tspan font-weight="700" fill="{TXT}">StockPilot MCP server</tspan><tspan dx="14" font-size="16" fill="{TEAL_L}">Python · FastMCP</tspan>', 22, TXT, raw=True)
rect(MX + MW - 18 - 178, MC + 15, 178, 28, TEAL, rx=14)
text(MX + MW - 18 - 89, MC + 34, "added after launch", 15, "#042f2e", 700, "middle", fit=(MX + MW - 190, MX + MW - 24))
IX = MX + 18; IW = MW - 36                     # 246 .. 1134
aw = 320; bw = IW - aw - 16
block(IX, RA, aw, RAH, "Local stdio mode", [(f'<tspan font-family="{MONO}" fill="{TEAL_L}">login</tspan> tool opens a loopback',), "sign-in page"], "terminal", icol=TEAL_L, **MCPC)
block(IX + aw + 16, RA, bw, RAH, "OAuth 2.1 authorization server", ["Dynamic client registration · PKCE S256 · revocation", "Refresh-token rotation · browser sign-in page"], "shield", icol=TEAL_L, **MCPC)
# middleware
rect(IX, RB, IW, RBH, MCPC["fill"], MCPC["stroke"], 1.2, 10)
icon("layers", IX + 14, RB + 11, TEAL_L)
text(IX + 46, RB + 28, "Middleware", 17, TXT, 600)
cw = IW / 3
cols = [("Identity", ["re-applies tool filtering on stdio"]),
        ("Audit log", ["no personal data"]),
        ("PermissionWatch", [(f'sends <tspan font-family="{MONO}" fill="{TEAL_L}">tools/list_changed</tspan>',), "when a role changes"])]
for i, (nm, ls_) in enumerate(cols):
    cx = IX + cw * i
    if i: add(f'<path d="M{cx:.0f} {RB+44}V{RB+RBH-14}" stroke="#1f6f6b" stroke-width="1"/>')
    fit = (cx + 8, cx + cw - 8)
    text(round(cx + 16), RB + 58, nm, 15, TXT, 600, fit=fit)
    for j, l in enumerate(ls_):
        raw = isinstance(l, tuple)
        text(round(cx + 16), RB + 79 + 20 * j, l[0] if raw else l, 15, SUB, fit=fit, raw=raw)
# token store + tools
block(IX, RC, aw, RCH, "Token store · SQLite", ["Tokens stored as SHA-256 hashes", "User's API token Fernet-encrypted"], "lock", icol=TEAL_L, **MCPC)
tx = IX + aw + 16
rect(tx, RC, bw, RCH, "#0d2a2f", TEAL, 1.8, 10)
icon("grid", tx + 14, RC + 11, TEAL_L)
text(tx + 46, RC + 28, "68 tools · 7 domains", 17, TXT, 700, fit=(tx + 10, tx + bw - 10))
text(tx + 16, RC + 52, f'Filtered per user by their <tspan font-weight="700" fill="{TEAL_L}">LIVE</tspan> permission matrix', 15, SUB, fit=(tx + 10, tx + bw - 10), raw=True)
rect(tx + 16, RC + 64, 206, 28, "#2a2110", AMBER, 1.2, 8)
text(tx + 16 + 103, RC + 83, "can(feature, action)", 15, AMBER_L, None, "middle", MONO, fit=(tx + 20, tx + 218))

cy = (MC + MCB) // 2
for i, l in enumerate(["Web app calls", "the API directly;", "AI assistants", "use MCP"]):
    text(48, cy - 30 + 21 * i, l, 15, MUTED, fit=(40, 168))

# ---------------- lane 3: API
lane(L3, L3H, "API")
icon("server", 100, L3 + 10, SLATE, 22)
text(132, L3 + 28, f'<tspan font-weight="700" fill="{TXT}">Django REST API</tspan><tspan dx="12" font-size="15" fill="{SUB}">Django 5 + DRF</tspan>', 19, TXT, raw=True)
block(48, R1, 340, R1H, "Custom JWT auth", ["exp / iat claims", "Password fingerprint: a password", "change revokes sessions"], "key")
block(404, R1, 340, R1H, "Tenant scoping", ["Restaurant → Branch", "Owners choose a branch,", "employees are pinned to theirs"], "tenant")
block(760, R1, 392, R1H, "Dynamic RBAC", ["Role → Permission(feature, action)", "HTTP method → CRUD action", "Owners have a full matrix"], "shield",
      fill="url(#rbac)", stroke=AMBER, sw=1.8, tcol=AMBER_L, icol=AMBER, lcol="#e9dcc0")
text(48, DM, "DOMAIN MODULES", 15, MUTED, 700, ls="2.2")
mods = [(215, "Inventory", ["QR-labelled stock boxes", "Stages · FIFO"], "box"),
        (262, "Scheduling", ["Automatic roster builder:", "availability, 3-day fatigue rule,", "fair hours, overtime pay"], "calendar"),
        (225, "Restaurant", ["Branches · shifts", "Machines + temperature", "alerts · pay rates"], "store"),
        (230, "Orders", ["Menu · FIFO stock", "deduction · ARIMA sales", "and purchase forecasts"], "receipt"),
        (124, "Users", ["Accounts", "and roles"], "users")]
x = 48
for w, t_, ls_, ic in mods:
    block(x, R2, w, R2H, t_, ls_, ic)
    x += w + 12

# ---------------- lane 4: data and services
lane(L4, L4H, "DATA AND SERVICES")
rect(48, C4, 408, C4H, CARD["fill"], CARD["stroke"], 1.2, 10)
icon("database", 64, C4 + 14, SLATE, 26); text(102, C4 + 34, "SQLite database", 17, TXT, 600, fit=(98, 262)); text(102, C4 + 57, "Django ORM", 15, SUB)
add(f'<path d="M270 {C4+14}V{C4+C4H-14}" stroke="#2e3d5a" stroke-width="1"/>')
icon("folder", 286, C4 + 14, SLATE, 26); text(324, C4 + 34, "Media storage", 17, TXT, 600, fit=(320, 448)); text(324, C4 + 57, "Uploaded files", 15, SUB, fit=(320, 448))
block(488, C4, 324, C4H, "Firebase Cloud Messaging", ["Optional · fails with an honest 503"], "bell", fill="#131c2e", stroke=SLATE, dash="7 5", icol=SLATE)
block(828, C4, 324, C4H, "Google Gemini", ["Optional · fails with an honest 503"], "sparkle", fill="#131c2e", stroke=SLATE, dash="7 5", icol=SLATE)

# ---------------- arrows (drawn last; all vertical, none cross)
g1 = (C1 + C1H + MC) // 2 + 2
arrow(178, C1 + C1H, L3, ORANGE, "orange");            pill(178, g1, "JWT · REST", ORANGE)
arrow(470, C1 + C1H, MC, TEAL_L, "teal");              pill(470, g1, "stdio", TEAL_L)
arrow(892, C1 + C1H, MC, TEAL_L, "teal");              pill(892, g1, "Streamable HTTP · OAuth 2.1", TEAL_L)
g2 = (MCB + L3) // 2
arrow(406, MCB, L3, TEAL_L, "teal");                   pill(406, g2, "as the user · Bearer token", TEAL_L)
arrow(900, L3, MCB, AMBER, "amber", dash="5 4");       pill(900, g2, "permission matrix → tool list", AMBER, AMBER_L)
g3 = L3 + L3H + 32
arrow(270, L3 + L3H, C4, SLATE, "slate");              pill(270, g3, "ORM · files", SLATE)
arrow(650, L3 + L3H, C4, SLATE, "slate", dash="7 5"); pill(650, g3, "push alerts", SLATE)
arrow(990, L3 + L3H, C4, SLATE, "slate", dash="7 5"); pill(990, g3, "in-app assistant", SLATE)
add('</svg>')

svg = "\n".join(out).replace("000000000000000", "")
IMAGES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "images")
os.makedirs(IMAGES, exist_ok=True)
open(os.path.join(IMAGES, "architecture.svg"), "w", encoding="utf-8", newline="\n").write(svg + "\n")

print("H", H, "bytes", len(svg.encode()))
