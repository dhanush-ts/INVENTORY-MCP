# Security

StockPilot is a multi-tenant API: many restaurant groups share one deployment, and
an AI agent (through the MCP server in `../mcp_server`) can call it on a user's
behalf. This document explains how access is controlled and records the
security review done before the API was opened to AI agents. Every finding has a
regression test in [`security_tests/`](security_tests) that attacks the running
API over HTTP.

```bash
python devtools/run_test_backend.py        # throwaway DB copy + a second synthetic tenant
python -m pytest security_tests -q         # 46 tests
```

## The access model

A request passes three independent checks:

| Layer | Question | Where |
|---|---|---|
| **Authentication** | Who is calling? | `authentication/custom_auth.py`: HS256 JWT pinned to one algorithm, `exp`/`iat` required, 24 h lifetime, bound to the password (see S1) |
| **Dynamic RBAC** | May this *role* do this *action* on this *feature*? | `GenericRoleBasedPermission`: each view declares a `functionality_type`, and the HTTP method maps to create/read/update/delete. Employee roles hold `(functionality, action)` permission rows that admins edit live in the Django admin. Owners get the matrix in `user_manager/helper.py` |
| **Tenant isolation** | Does this object belong to the caller's restaurant/branch? | `utils/tenancy.py`: every query is filtered to the caller's branches. Objects of another tenant answer **404**, exactly like ids that don't exist |

`GET /api/auth/permissions/` returns the caller's permission matrix. The web sidebar
and the MCP server's tool list are both built from it, so changing a role in the
admin changes what a person (and their AI assistant) can see and do, with no deploy
needed.

## Findings and fixes

| # | Finding | Severity | Fix | Tests |
|---|---|---|---|---|
| S1 | **Weak tokens and login.** Tokens lived 365 days and survived password changes; `algorithms` was passed as a string; a wrong password returned **500** (the view fell through and returned `None`); "user not found" (404) and "wrong password" differed, so phone numbers could be enumerated; no brute-force limit. | High | 24 h tokens (`JWT_ACCESS_TTL_HOURS`), `algorithms=["HS256"]`, `exp`/`iat` required. Each token carries a fingerprint of the password hash, so changing the password revokes every older token, and the change endpoint returns a fresh token for the current session. One 401 for every bad login, with a dummy hash check for unknown numbers (equal timing). Throttled per account (`LOGIN_RATE_LIMIT`) and per IP (`LOGIN_IP_RATE_LIMIT`). New passwords go through Django's password validators. | `TestLogin`, `TestTokens` |
| S2 | **Tenant breakout through `?branch=`.** Owners choose a branch with `?branch=<id>`, which was never checked against their restaurant, so any owner could read and write any branch of any tenant. | Critical | `resolve_branch_id()` accepts only the owner's own branches (else 404) and pins employees to their branch. | `TestBranchParameter` |
| S3 | **Objects of other tenants by id (BOLA/IDOR).** About 20 endpoints looked objects up by id without a tenant filter: QR stock labels, raw materials, machines and readings, pay rates, staffing requirements, shifts, menu items, schedules, cancel requests, open shifts, punches and available employees. An order could even consume **another restaurant's stock**. | Critical | All lookups go through `scope()` / `get_scoped()`. Foreign ids are 404. Writes also check that referenced objects (ingredients, stages, employees, shifts) belong to the same tenant. | `TestCrossTenantObjects` |
| S4 | **Scheduler and broadcasts crossed tenants.** The automatic scheduler picked candidates from *every* tenant's employees; "schedule already exists" was checked globally, so one branch blocked every other branch on that date; open-shift push notifications went to other tenants' staff; abnormal machine readings, "dates with a roster" and the AI assistant's context covered all tenants (the assistant sent every tenant's inventory to Gemini). | Critical | Candidate pool, existence check, broadcasts, reports and the assistant prompt are all limited to the branch. | `TestScheduler`, `TestCrossTenantObjects` |
| S5 | **Privilege escalation through the profile endpoint.** `PATCH /api/user/profile/` used serializers that left `role` and `branch` writable for employees (a cook could make themselves manager) and `restaurant` writable for owners (taking over another tenant). | Critical | Dedicated serializers with those fields read-only. Staff are created through a separate serializer where the view sets role and branch. | `TestProfileMassAssignment` |
| S6 | **Missing role checks.** The Excel menu import had `permissions_classed` (a typo), so no RBAC check ran. Managers could create other managers. Any employee could request cancellation of *someone else's* shift, and anyone with the update permission could approve any request, including their own, or rewrite its schedule and reason. | High | Typo fixed. Only owners add managers. Employees can cancel only their own shifts. Managers decide on staff requests, and the owner decides on managers' requests. Only `is_approved` can change. | `TestRoleChecks` |
| S7 | **Unsafe uploads.** Branch photos were saved with `objects.create()`, which skips validation, so any file (HTML, SVG) was stored and served from `/media/`: stored XSS. No size limits; the spreadsheet import accepted anything. | High | `utils/uploads.py`: extension allowlist, `MAX_UPLOAD_MB` cap, and the bytes must decode as JPEG/PNG/WebP (Pillow `verify`). Spreadsheets must be real `.xlsx`/`.xls` containers, max 500 rows. The same rules apply to profile photos. | `TestUploads` |
| S8 | **Optional integrations broke the app.** Firebase and Gemini were initialised at import time (no credentials = no boot), and assistant errors returned **400** with the raw upstream message. | Medium | Both are optional. Without Firebase, pushes are skipped. Without Gemini or during an outage, the assistant answers **503** with a neutral message. | `TestOptionalAI` |
| S9 | **User data as SQL identifiers.** Stock statistics used stage names (free text) as annotation aliases. | Low | Aliases are generated (`s_<id>`), never taken from data. | `TestInjection` |
| S10 | **Open CORS and hosts.** `CORS_ORIGIN_ALLOW_ALL` with credentials, `ALLOWED_HOSTS=['*']`. | Medium | Both come from the environment, defaulting to localhost. Auth is a bearer header (no cookies), so credentials are off. | `TestCors` |

### Correctness bugs found during the review

Not security issues, but found while reading the same code paths, and fixed:

- **Scheduler join fan-out.** Joining availability inside the hour-sum query
  duplicated employees with several matching slots and multiplied their hours. A
  duplicate assignment then failed half-way through a roster with no transaction.
  Availability is now a subquery, and the roster is built in one transaction.
- **Fatigue rule.** The scheduler skipped anyone who worked *any* of the previous 3
  days. It now applies the rule the open-shift feature already used: skip only
  people who worked all 3 days in a row.
- **Weekly earnings** used `annotate(filter=Q(...))`, which adds an annotation named
  `filter` instead of filtering, so "this week" showed all-time totals.
- **Missed-punch report** ignored its date parameter.
- **Push notifications:** a circular import left `Employee` undefined in the
  notification helper, so manager alerts never sent. Cancel-request messages did
  `str - date` (TypeError). Machine alerts compared `None` with numbers and quoted
  the evening reading for morning and afternoon alerts.
- **A 204 with a body.** Clearing a day's roster answered `204 No Content` with a
  `{}` body, which HTTP forbids. Clients rightly skip a 204's body, so on a
  kept-alive connection those two bytes were read as the start of the *next*
  response (`illegal status line: b'{}HTTP/1.1 200 OK'`). Browsers rarely reuse
  the connection right away, so the web app never showed it. The MCP server's pooled
  HTTP client did, as an intermittent 500 on an unrelated sign-in. Fixed, with a
  raw-socket regression test (`TestHttpProtocol`).

## Secrets

- Every secret is read from `backend/.env` (see [`.env.example`](.env.example)):
  `SECRET_KEY`, `JWT_ACCESS_SECRET`, `GEMINI_API_KEY`, and the Firebase
  service-account file path. None are in the repository.
- `.env`, `fcm_config.json`, `db.sqlite3`, `media/` and the test-account file are
  git-ignored.
- The test harness generates new random secrets on every run and never loads
  Firebase credentials.

## Known limitations

- New staff accounts start with a default password until they change it. A
  set-password link sent by SMS or email would be better.
- Rate-limit counters use the in-process cache. With several workers, point
  `CACHES` at Redis so limits are shared.
- Tokens are stored in the browser's `localStorage` by the web app. An HttpOnly
  cookie with CSRF protection would be stronger against XSS.

## Reporting

Please report vulnerabilities privately to the maintainers rather than in a public
issue.
