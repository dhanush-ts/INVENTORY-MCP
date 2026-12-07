<p align="center">
  <img src="docs/images/banner.svg" alt="StockPilot" width="100%">
</p>

<p align="center">
  <img alt="Python 3.11" src="https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white">
  <img alt="Django 5.1" src="https://img.shields.io/badge/Django-5.1-092E20?logo=django&logoColor=white">
  <img alt="DRF" src="https://img.shields.io/badge/DRF-3.15-A30000">
  <img alt="React 18" src="https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black">
  <img alt="Vite 6" src="https://img.shields.io/badge/Vite-6-646CFF?logo=vite&logoColor=white">
  <img alt="MCP" src="https://img.shields.io/badge/MCP-FastMCP-14b8a6">
  <img alt="OAuth 2.1" src="https://img.shields.io/badge/OAuth-2.1%20%2B%20PKCE-0f766e">
  <img alt="Tests" src="https://img.shields.io/badge/tests-81%20passing-22c55e">
</p>

<p align="center">
  <img src="docs/images/hero.webp" alt="StockPilot screens: dashboard, stage board, roster and forecasts" width="100%">
</p>

> **Built for an early-stage Canadian startup · in compliance review · launching soon.**
> There is no public demo link until launch. Everything here runs on `localhost`, and
> every screenshot and video uses demo data.

## What it does

StockPilot runs the back of house for restaurant groups with several branches. Every
restaurant is a tenant, and every branch has its own stock, staff and machines.

- **Inventory you can trust.** Stock arrives in QR-labelled boxes that move between
  stages (Freezer → Kitchen) on a drag-and-drop board. The API enforces
  **first-in, first-out**, so a newer box can't jump the queue. Orders deduct
  ingredients from the oldest box, and the whole order fails cleanly if anything runs out.
- **Rosters in one click.** The scheduler staffs every shift from available employees,
  rests anyone on a 3-day streak, favours whoever worked the fewest hours in the
  last two weeks, and estimates labour cost with weekly overtime. It all happens in
  one transaction. Staff swap shifts through cancellation requests and open shifts
  that colleagues can claim.
- **Dynamic RBAC.** Roles are data, not code. Create as many roles as you want and
  as many permissions as you want: a role is a set of `Permission(feature, action)` rows,
  and each HTTP method maps to a CRUD action. The **same matrix** drives the API's checks,
  the web app's menus and, since the MCP layer, the AI's tool list. Change a role, and all three follow.
- **Forecasts.** ARIMA models turn order history into per-dish sales forecasts and a
  purchase order of raw-material packs, net of what's already in stock.
- **Kitchen machines.** Three temperature readings a day. Out-of-range values send a
  push alert to the branch's managers.

| Drag-and-drop stages, FIFO enforced by the API | A whole day's roster in one click |
|---|---|
| <img src="docs/images/video-drag-and-drop.webp" alt="Dragging stock boxes between stages; the API refuses a FIFO violation"> | <img src="docs/images/video-auto-schedule.webp" alt="One click builds a fully staffed roster with estimated pay"> |

<p align="center">
  <img src="docs/images/rbac-matrix.svg" alt="Permission matrix: five roles by 25 features, each cell showing create, read, update and delete, with pages and AI tools per role" width="100%">
  <br><sub><b>Dynamic RBAC</b>, drawn from the real permission data: unlimited roles, any permissions. Every square is one database row; switch it and the API, the sidebar and the AI's tools change together, with no deploy.</sub>
</p>

<p align="center">
  <img src="docs/images/video-roles-admin.webp" alt="Creating a role in the admin and adding permissions one by one; the Cook's app gains a Menu section and the AI gains a tool" width="88%">
  <br><sub><b>Roles are data:</b> build a role permission by permission, or change a live one. Saved: no deploy, no restart, and the Cook's app and AI tools update.</sub>
</p>

## Architecture

<p align="center">
  <img src="docs/images/architecture.svg" alt="Architecture: web app and AI assistants, the MCP layer, the Django API with dynamic RBAC and tenant scoping, data and optional services" width="100%">
</p>

Three packages share one repo:

| Package | What it is |
|---|---|
| [`backend/`](backend) | Django 5 + DRF API: JWT auth, dynamic RBAC, tenant scoping, inventory, scheduling, orders, forecasts. |
| [`frontend/`](frontend) | React 18 + Vite web app. Its sidebar is built from the signed-in user's permission matrix. |
| [`mcp_server/`](mcp_server) | The MCP layer: lets any AI assistant use StockPilot as the signed-in user. |

## The MCP layer: StockPilot for AI assistants

> **Added after delivery.** StockPilot shipped as a web app. This layer was built
> afterwards, on top of the existing API, without forking its logic. It authenticates
> users through the API and reads their permissions from the API, so there is still
> exactly one place that decides who can do what.

The server exposes **68 tools** (inventory, machines, staff, scheduling, orders,
forecasts, exports) and **4 prompts**. Each tool declares the `(feature, action)` it
needs. A user's AI sees only the tools their live permission matrix grants:

| Role | Web app pages | AI tools |
|---|---|---|
| Owner (all branches, `use_branch` to switch) | 12 | 58 |
| Manager | 12 | 65 |
| Cashier | 8 | 31 |
| Supervisor | 6 | 27 |
| Cook | 6 | 26 |

These counts come from the shipped role configuration. The tests compare each role's
tool list with its live matrix, not with fixed numbers.

**Connecting a remote client** (ChatGPT, Claude connectors, Cursor) uses OAuth 2.1:
discovery, dynamic client registration, PKCE, refresh-token rotation and revocation.
The user signs in on StockPilot's own page, and the AI never sees the password.

```mermaid
sequenceDiagram
    autonumber
    participant AI as AI client
    participant MCP as StockPilot MCP
    participant U as User (browser)
    participant API as StockPilot API
    AI->>MCP: POST /mcp (no token)
    MCP-->>AI: 401 + resource metadata
    AI->>MCP: discover, register client (RFC 7591)
    AI->>U: open /authorize (PKCE S256)
    U->>MCP: sign in on StockPilot's page
    MCP->>API: POST /auth/login (as the user)
    API-->>MCP: API token (encrypted at rest)
    MCP-->>AI: code → opaque spk_ access + refresh tokens
    AI->>MCP: tools/list
    MCP->>API: GET /auth/permissions
    API-->>MCP: live permission matrix
    MCP-->>AI: only the tools this role allows
```

**Claude Desktop** runs the same server locally over stdio. Say *"log me in to
StockPilot"*: a sign-in page opens on `127.0.0.1`, and when you finish, the server
sends `tools/list_changed` and your role's tools appear.

```mermaid
sequenceDiagram
    autonumber
    participant C as Claude Desktop
    participant MCP as StockPilot MCP (stdio)
    participant B as Browser (127.0.0.1:random)
    participant API as StockPilot API
    C->>MCP: call login
    MCP->>B: open loopback sign-in page
    B->>MCP: credentials (never enter the chat)
    MCP->>API: POST /auth/login
    API-->>MCP: API token
    MCP-->>C: signed in + notifications/tools/list_changed
    C->>MCP: generate_roster(day="tomorrow")
    MCP->>API: POST /schedule/branch-schedule/… (as the user)
    API-->>MCP: roster
    MCP-->>C: shifts, gaps, estimated cost
```

<p align="center">
  <img src="docs/images/screens/mcp-sign-in-dark.webp" alt="StockPilot MCP sign-in page" width="70%">
</p>

<!-- CLAUDE_DESKTOP_SCREENSHOTS -->

**Things to ask, by role**

| Role | Try |
|---|---|
| Owner | *"Switch to the Trichy branch and give me this morning's briefing."* · *"What should we order for next week? Show it as a table."* |
| Manager | *"Plan next week's roster and tell me which shifts are still understaffed."* · *"Which machines had abnormal readings this week?"* |
| Supervisor | *"What expires in the next two days? What should we use first?"* · *"Show the missed punches from yesterday."* |
| Cashier | *"Ring up two Chicken Burgers and a Garlic Bread."* · *"Export today's orders as a CSV."* |
| Cook | *"What are my shifts this week, and how much have I earned so far?"* · *"Are there open shifts I can pick up?"* |

Design notes, security properties and the full tool catalogue are in
[`mcp_server/README.md`](mcp_server/README.md).

## Run it locally

You need Python 3.11, [uv](https://docs.astral.sh/uv/) and Node 20+.

```bash
# 1. API: http://localhost:8000
cd backend
uv venv --python 3.11 .venv && uv pip install --python .venv -r requirements.txt
cp .env.example .env              # set SECRET_KEY and JWT_ACCESS_SECRET
.venv/Scripts/python manage.py migrate      # macOS/Linux: .venv/bin/python
.venv/Scripts/python manage.py runserver

# 2. Web app: http://localhost:5173
cd frontend
npm install
cp .env.example .env              # VITE_API_URL=http://localhost:8000/api/
npm run dev

# 3. MCP server (optional): http://localhost:9000/mcp
cd mcp_server
uv sync
cp .env.example .env
uv run stockpilot-mcp             # or add it to Claude Desktop: see mcp_server/README.md
```

Firebase push and the Gemini assistant are optional. Without credentials, those
features return an honest `503` and everything else works.

**Tests** run against a throwaway copy of the database, plus a synthetic second
tenant used to prove isolation:

```bash
cd backend && .venv/Scripts/python devtools/run_test_backend.py 8765   # keep it running
cd backend && .venv/Scripts/python -m pytest security_tests -q          # 47 API security tests
cd mcp_server && uv run pytest -q                                       # 34 end-to-end MCP tests
```

## Repository layout

```
backend/
  authentication/      JWT auth, roles, permissions, the RBAC permission class
  inventory/           raw materials, stages, QR-labelled stock boxes (FIFO)
  schedule/            automatic roster, punches, cancellations, open shifts
  restaurant/          branches, shifts, staffing needs, pay rates, machines
  order/               menu, orders, ARIMA forecasts, Excel import
  user_manager/        owners, employees, availability, profiles
  utils/tenancy.py     the one place that scopes queries to a tenant/branch
  security_tests/      47 HTTP-level regression tests
  devtools/            test/demo harness (DB copy, synthetic tenant)
  SECURITY.md          access model, findings and fixes
frontend/src/          React app (pages, sidebar built from permissions)
mcp_server/src/        StockPilot MCP server (OAuth 2.1, stdio, tools, prompts)
docs/                  images, videos and the scripts that produce them
```

## Gallery

<table>
<tr><th colspan="2">Owner: forecasts, machines and rosters across branches</th></tr>
<tr>
<td><img src="docs/images/screens/owner-sales-prediction.webp" alt="Per-dish sales forecast for the next 7 days"></td>
<td><img src="docs/images/screens/owner-order-prediction.webp" alt="Purchase forecast: packs to order, net of stock"></td>
</tr>
<tr>
<td><img src="docs/images/screens/owner-machine-condition.webp" alt="Today's machine temperature readings against safe ranges"></td>
<td><img src="docs/images/screens/owner-branch-schedule.webp" alt="A day's roster with coverage per role and estimated pay"></td>
</tr>
<tr><th colspan="2">Manager · Supervisor</th></tr>
<tr>
<td><img src="docs/images/screens/manager-stages.webp" alt="Stage board: stock boxes per stage with expiry and % left"></td>
<td><img src="docs/images/screens/supervisor-availability.webp" alt="Weekly availability"></td>
</tr>
<tr><th colspan="2">Cashier · Inventory</th></tr>
<tr>
<td><img src="docs/images/screens/cashier-menu.webp" alt="Checkout: each dish is available only if the Kitchen stage holds its ingredients"></td>
<td><img src="docs/images/screens/owner-current-products.webp" alt="Raw materials"></td>
</tr>
<tr><th colspan="2">Dark mode</th></tr>
<tr>
<td><img src="docs/images/screens/owner-stages-dark.webp" alt="Stage board, dark mode"></td>
<td><img src="docs/images/screens/owner-sales-prediction-dark.webp" alt="Sales forecast, dark mode"></td>
</tr>
</table>

## Engineering highlights

- **One permission matrix, three consumers.** The API checks it on every request, the
  web app builds its menus from it, and the MCP server filters tools by it, live. A
  role change reaches an open AI session within 30 seconds (the cache TTL), and the
  server sends `tools/list_changed`. While building the MCP layer I found the web app still had two
  hard-coded role checks, and replaced them with permission checks.
- **Tenant isolation lives in one module.** `utils/tenancy.py` scopes every query.
  Another tenant's ids return `404`, not `403`, so ids can't be probed. The tests run
  against a synthetic second tenant to prove it.
- **Sessions end when they should.** API tokens carry a fingerprint of the password
  hash, so a password change signs out every session, including the user's AI
  assistants. Login is rate-limited per account and per IP, and wrong numbers and
  wrong passwords get the same answer, so accounts can't be enumerated.
- **The MCP server never holds a password or touches the database.** Clients get
  opaque tokens, stored only as SHA-256 hashes. The user's API token is
  Fernet-encrypted. File uploads use per-tool allowlists, and local paths are allowed
  only in local mode. Media downloads are pinned to the API host, because the
  request carries the user's token.
- **A scheduler that holds up.** Availability is resolved in a subquery (a join used
  to double-count hours), the fatigue rule matches the open-shift feature, and the
  whole roster is one transaction.
- **Bugs a second client exposes.** Clearing a roster sent a body with an HTTP 204. Browsers
  never showed it, but the MCP server's pooled HTTP client did, as an intermittent
  failure on an unrelated request. It's fixed and covered by a raw-socket regression
  test.
- **Reproducible visuals.** Every screenshot and video in this README is produced by
  scripts in [`docs/tools/`](docs/tools), using Playwright and Edge against a
  throwaway copy of the demo database.

The security review (access model, every finding, how it was fixed and tested) is in
[`backend/SECURITY.md`](backend/SECURITY.md).
