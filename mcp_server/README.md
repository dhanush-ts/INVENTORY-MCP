# StockPilot MCP server

Lets any AI assistant (Claude Desktop, Claude.ai connectors, ChatGPT, Cursor) work
in StockPilot **as the signed-in user**: check stock, build tomorrow's roster,
forecast purchases or ring up an order, with exactly the permissions that user has
in the web app.

> **Built after delivery.** StockPilot shipped as a web app (Django API + React).
> This MCP layer was added afterwards, on top of the existing API. It reuses the
> API's own authentication and RBAC rather than reimplementing them, so the API
> stays the single source of truth for who can do what.

## Design in one paragraph

The MCP server never holds a password and never touches the database. A user signs
in on a page the server hosts. The server exchanges the credentials for a normal
StockPilot API token, encrypts that token at rest (Fernet), and hands the AI client
only an opaque OAuth token of its own. Every tool call goes to the API as that user.
The tool list comes from the user's **live permission matrix**
(`GET /api/auth/permissions/`), not from hard-coded roles. Each tool declares the
`(feature, action)` it needs, so if an owner edits a role in StockPilot, the AI's
tools change with it.

```
AI client ──OAuth 2.1 / stdio──► StockPilot MCP ──Bearer <user's API token>──► StockPilot API ──► DB
              opaque spk_ token     │  tool filter = user's live RBAC matrix       (authz + tenancy enforced here too)
                                    └─ SQLite: hashed tokens, Fernet-encrypted API tokens
```

## What the AI can do: 68 tools, filtered per user

| Role (seed data) | Tools visible |
|---|---|
| Owner | 58 (all branches, `use_branch` to switch) |
| Manager | 65 |
| Cashier | 31 |
| Supervisor | 27 |
| Cook | 26 |

Roles are data, not code: these counts are what the shipped role configuration
grants today, and the tests check the tool list against the live matrix rather
than against these numbers.

| Area | Tools (required permission) |
|---|---|
| **Account** | `whoami`, `my_permissions`, `sign_out`; `update_my_profile`, `upload_profile_photo` (profile·update); `list_branches` (branch·read); `use_branch` (owner); `add_branch` (branch·create) |
| **Inventory** | `inventory_options`; `list_raw_materials` / `add_raw_material` / `delete_raw_material` (raw_material·r/c/d); `list_stock`, `stock_summary`, `expiring_stock` (stock·read); `scan_qr_code`, `update_stock_box`, `release_qr_code` (qr_code·r/u/d) |
| **Machines** | `list_machines`, `add_machine`, `delete_machine` (machine); `record_machine_reading`, `machine_history`, `machine_readings_on`, `abnormal_machine_readings` (machine_condition) |
| **Workforce** | `list_employees`, `add_employee` (employee); `list_availability`, `add_my_availability`, `delete_availability`; `list_pay_rates`, `set_pay_rate` (employee_pay); `list_shifts`, `create_shift`, `update_shift`, `delete_shift` (shift); `get_shift_staffing`, `set_shift_staffing` (emp_requirement) |
| **Scheduling** | `generate_roster` (**automatic scheduler**), `get_roster`, `clear_roster`, `roster_dates` (branch_schedule); `find_available_staff`; `assign_shift`, `unassign_shift`; `my_shifts`, `my_earnings`; `missed_punches`, `record_punch`; `request_shift_cancellation`, `my_cancellation_requests`, `pending_cancellation_requests`, `decide_cancellation`; `list_open_shifts`, `post_open_shift`, `claim_open_shift` |
| **Orders & forecasts** | `list_menu`, `add_menu_item`, `remove_menu_item`, `import_menu_from_excel`; `place_order` (customer_order·create, FIFO stock deduction); `order_history`, `sales_summary`; `forecast_sales`, `forecast_purchase_order` (ARIMA) |
| **Files** | `export_orders_csv`, `export_roster_csv`, `download_media` |

Every tool carries MCP annotations (`readOnlyHint`, `destructiveHint`,
`idempotentHint`), so clients ask the human before deleting a shift or clearing a
roster. **Prompts**: `morning_briefing`, `weekly_purchase_plan`,
`plan_next_week_roster`, `my_week`. Like tools, each is shown only to roles that can
run all of its steps.

## Two ways to connect

### Remote: Streamable HTTP + OAuth 2.1 (ChatGPT, Claude connectors, Cursor)

```bash
cd mcp_server
uv sync
cp .env.example .env          # point STOCKPILOT_MCP_BACKEND_URL at the API
uv run stockpilot-mcp         # http://localhost:9000/mcp, health at /health
```

Add `http://localhost:9000/mcp` as a connector. The client discovers everything
itself:

- protected-resource metadata (RFC 9728) and authorization-server metadata (RFC 8414);
- dynamic client registration (RFC 7591);
- authorization code + **PKCE S256** only;
- **refresh-token rotation**: each refresh token works once, and the old access token dies with it;
- revocation (RFC 7009).

The browser sign-in page sends a strict CSP, `frame-ancestors 'none'` and
`no-store`. It locks out after repeated failures and has an explicit Deny.

### Local: stdio for Claude Desktop

```jsonc
// %APPDATA%\Claude\claude_desktop_config.json
{
  "mcpServers": {
    "stockpilot": {
      "command": "uv",
      "args": ["--directory", "C:/path/to/mcp_server", "run", "stockpilot-mcp-stdio"],
      "env": { "STOCKPILOT_MCP_BACKEND_URL": "http://localhost:8000" }
    }
  }
}
```

Say *"log me in to StockPilot"*. The `login` tool opens a sign-in page on
`127.0.0.1` at a random port, waits for you, and then sends
`notifications/tools/list_changed`, so your role's tools appear without a restart.
The session survives restarts; `login_status` and `sign_out` do what they say.

MCP's stdio transport has no per-request auth, so FastMCP skips per-tool
authorization there. `LocalIdentityMiddleware` re-applies the same permission
checks to `tools/list`, `prompts/list` **and** `tools/call`, so a hidden tool can't
be called by name either.

## Security properties

- **Same permissions as the web app, live.** The matrix is cached for
  `PERMISSIONS_TTL` (30 s). When it changes, `PermissionWatch` sends
  `tools/list_changed` to the open session.
- **Password change = AI cut off.** API tokens are bound to a fingerprint of the
  password hash. After a change the API answers 401, and the MCP server revokes the
  whole grant.
- **Tenant isolation is enforced by the API**, not trusted to the AI. An owner's
  `use_branch` is validated against their own branches, and other tenants' ids
  return "Not found".
- **Tokens:** clients get opaque `spk_at_…` / `spk_rt_…` strings, stored only as
  SHA-256 hashes. The user's API token is Fernet-encrypted at rest.
- **Files:**
  - Uploads take a local path in stdio mode only, never over HTTP, where the path would be the server's disk.
  - Each tool has its own extension allowlist (images for photos, `.xlsx/.xls` for the menu import), with a 5 MB cap.
  - `~/.ssh/id_rsa` or `.env` is on no allowlist.
  - Downloads are saved to `~/Downloads/StockPilot`.
  - Media links are fetched only from the configured backend host, because the request carries the user's token.
- **Audit log:** one line per call (`tool`, `role:account_id`, status, ms). It
  never records phone numbers, names or arguments, and a test asserts this.
- `mask_error_details=True`: unexpected exceptions don't leak internals to the model.

## Tests

The tests run end to end: a real MCP server process, the real Django API on a
**copy** of the database plus a synthetic second tenant, and the real OAuth flow
with a scripted browser.

```bash
# terminal 1: API on a throwaway DB copy (never the real DB)
cd backend && .venv/Scripts/python devtools/run_test_backend.py 8765
# terminal 2
cd mcp_server && uv run pytest -q          # 34 tests
```

- `test_e2e.py`:
  - OAuth discovery, PKCE, single-use codes, rotation, revocation, hashed storage;
  - sign-in page hardening;
  - for **each of the 5 roles**, the visible tool list equals what that user's live RBAC matrix grants;
  - a permission removed in the database disappears from the AI's tool list mid-session;
  - owner branch switching, cross-tenant "Not found", the auto-roster end to end;
  - password change revoking access;
  - no personal data in the audit log.
- `test_local_mode.py`: Claude Desktop's flow (stdio child process, chat `login`, filtered tools, refusal of hidden tools, restart persistence, wrong password, cancel).
- `test_files.py`: CSV exports, photo upload from disk and download back, plus the allowlist, size cap, local-only paths and pinned media host.

Test accounts come from `backend/devtools/test_accounts.env` (git-ignored; see
`test_accounts.example.env`).

## Layout

```
src/stockpilot_mcp/
  server.py          composition root (OAuth provider, middleware, tools, /health)
  session.py         current user, permission checks can(feature, action), Api client
  backend.py         HTTP client for the StockPilot API (error mapping, timeouts)
  middleware.py      AuditLog, PermissionWatch, NeverEmptyResult
  auth/              OAuth 2.1 provider, encrypted SQLite store, permission cache, sign-in page
  local/             stdio mode: login tools, loopback sign-in server, identity middleware
  tools/             account, inventory, machines, workforce, scheduling, orders, files
  prompts.py
```
