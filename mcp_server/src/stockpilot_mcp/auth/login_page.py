"""The browser popup: GET /login shows the form, POST /login checks credentials.

This is the only place a human types a password. The AI client never sees it:
the browser talks to *this* server directly, and the client only ever receives
an opaque one-time code on its localhost callback.
"""

from __future__ import annotations

import html
from collections import defaultdict
from dataclasses import dataclass
from urllib.parse import urlparse

from mcp.server.auth.provider import AuthorizationParams, construct_redirect_uri
from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse, Response

from ..backend import BackendClient, LoginRateLimited
from .provider import StockPilotOAuthProvider

MAX_ATTEMPTS_PER_REQUEST = 5


@dataclass
class SignedIn:
    token: str
    role: str
    user_id: str
    name: str
    default_branch: int | None


async def verify_credentials(backend: BackendClient, mobile_no: str, password: str) -> SignedIn | str:
    """Shared by the OAuth page and local (stdio) mode. Returns SignedIn, or an
    error message to show on the form."""
    if not mobile_no or not password:
        return "Enter your mobile number and password."
    try:
        result = await backend.login(mobile_no, password)
    except LoginRateLimited:
        return "Too many attempts for this account. Wait a minute and try again."
    if result is None:
        return "Wrong mobile number or password."
    name = await backend.display_name(result.token, fallback=result.role.title())
    default_branch = None
    if result.role == "owner":
        # owners run several branches: start on their first one (switch with use_branch)
        try:
            branches = (await backend.request("GET", "restaurant/branch/", result.token)).get("branches") or []
            default_branch = branches[0]["id"] if branches else None
        except Exception:
            default_branch = None
    return SignedIn(result.token, result.role, result.user_id, name, default_branch)


def register_login_routes(mcp, provider: StockPilotOAuthProvider, backend: BackendClient):
    attempts: dict[str, int] = defaultdict(int)

    @mcp.custom_route("/login", methods=["GET"], include_in_schema=False)
    async def login_form(request: Request) -> Response:
        request_id = request.query_params.get("request", "")
        client = await provider.login_request_client(request_id)
        if client is None:
            return page(expired(), status=400)
        return page(form(request_id, client))

    @mcp.custom_route("/login", methods=["POST"], include_in_schema=False)
    async def login_submit(request: Request) -> Response:
        data = await request.form()
        request_id = str(data.get("request", ""))
        client = await provider.login_request_client(request_id)
        if client is None:
            return page(expired(), status=400)

        if data.get("action") == "deny":
            return await _deny(provider, request_id)

        mobile_no = str(data.get("mobile_no", "")).strip()
        password = str(data.get("password", ""))

        attempts[request_id] += 1
        if attempts[request_id] > MAX_ATTEMPTS_PER_REQUEST:
            await provider.store.delete_login_request(request_id)
            attempts.pop(request_id, None)
            return page(expired("Too many failed attempts. Start the connection again."), 429)

        outcome = await verify_credentials(backend, mobile_no, password)
        if isinstance(outcome, str):
            status = 429 if "Too many" in outcome else (400 if "Enter" in outcome else 401)
            return page(form(request_id, client, outcome, mobile_no), status)

        redirect_to = await provider.complete_login(
            request_id, outcome.role, outcome.user_id, outcome.name, outcome.token, outcome.default_branch)
        attempts.pop(request_id, None)
        return RedirectResponse(redirect_to, status_code=302)


async def _deny(provider: StockPilotOAuthProvider, request_id: str) -> Response:
    pending = await provider.store.get_login_request(request_id)
    await provider.store.delete_login_request(request_id)
    if pending is None:
        return page(expired(), 400)
    params = AuthorizationParams.model_validate(pending[1])
    url = construct_redirect_uri(
        str(params.redirect_uri),
        error="access_denied",
        error_description="The user denied access",
        state=params.state,
    )
    return RedirectResponse(url, status_code=302)


# ---------------------------------------------------------------- templates
LOGO = """<svg width="40" height="40" viewBox="0 0 40 40" aria-hidden="true">
<rect width="40" height="40" rx="10" fill="#0f766e"/>
<path d="M11 15l9-5 9 5v10l-9 5-9-5z" fill="none" stroke="#fff" stroke-width="2.2" stroke-linejoin="round"/>
<path d="M11 15l9 5 9-5M20 20v10" fill="none" stroke="#fff" stroke-width="2.2" stroke-linejoin="round"/>
<circle cx="30" cy="10" r="4.5" fill="#f59e0b"/></svg>"""


def page(body: str, status: int = 200) -> HTMLResponse:
    return HTMLResponse(
        f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sign in · StockPilot</title>
<style>
  :root {{ color-scheme: light dark; --accent:#0f766e; --accent2:#f59e0b; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; min-height:100vh; display:grid; place-items:center;
         font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
         background:radial-gradient(1200px 600px at 10% -10%, color-mix(in srgb, var(--accent) 18%, Canvas), Canvas);
         color:CanvasText; }}
  .card {{ width:min(420px,92vw); padding:32px; border-radius:18px; background:Canvas;
          border:1px solid color-mix(in srgb, CanvasText 12%, transparent);
          box-shadow:0 18px 50px color-mix(in srgb, CanvasText 12%, transparent); }}
  .brand {{ display:flex; align-items:center; gap:12px; margin-bottom:18px; }}
  .brand b {{ font-size:20px; letter-spacing:-.01em; }}
  h1 {{ margin:0 0 4px; font-size:22px; }}
  .sub {{ margin:0 0 18px; opacity:.75; }}
  .app {{ padding:12px 14px; border-radius:12px; margin-bottom:18px;
         background:color-mix(in srgb, var(--accent) 10%, transparent);
         border:1px solid color-mix(in srgb, var(--accent) 25%, transparent); }}
  .app small {{ display:block; margin-top:4px; opacity:.8; }}
  label {{ display:block; font-weight:600; margin:14px 0 6px; }}
  input {{ width:100%; padding:11px 12px; border-radius:10px; font:inherit;
          border:1px solid color-mix(in srgb, CanvasText 25%, transparent);
          background:Field; color:FieldText; }}
  input:focus {{ outline:2px solid var(--accent); outline-offset:1px; }}
  .row {{ display:flex; gap:10px; margin-top:22px; }}
  button {{ flex:1; padding:11px; border-radius:10px; font:inherit; font-weight:600;
           cursor:pointer; border:1px solid transparent; }}
  .primary {{ background:var(--accent); color:white; }}
  .secondary {{ background:transparent; color:inherit;
               border-color:color-mix(in srgb, CanvasText 25%, transparent); }}
  .error {{ color:#fff; background:#b42318; padding:10px 12px; border-radius:10px; }}
  ul {{ margin:8px 0 0; padding-left:18px; }}
  .foot {{ display:block; margin-top:18px; font-size:13px; opacity:.65; }}
</style></head>
<body><main class="card"><div class="brand">{LOGO}<b>StockPilot</b></div>{body}</main></body></html>""",
        status_code=status,
        headers={
            "Cache-Control": "no-store",
            "X-Frame-Options": "DENY",
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; img-src data:; "
                                       "form-action 'self'; frame-ancestors 'none'",
            "Referrer-Policy": "no-referrer",
        },
    )


def form(request_id, client, error: str = "", mobile_no: str = "", action: str = "/login") -> str:
    app = html.escape(client.client_name or "An AI application")
    hosts = sorted({urlparse(str(u)).netloc or str(u) for u in (client.redirect_uris or [])})
    where = html.escape(", ".join(hosts))
    sent_back = f"<small>It will be sent back to: {where}</small>" if where else ""
    err = f'<p class="error" role="alert">{html.escape(error)}</p>' if error else ""
    return f"""
<h1>Sign in to continue</h1>
<p class="sub">Connect your StockPilot account to an AI assistant.</p>
<div class="app"><strong>{app}</strong> wants to act on your behalf.{sent_back}
<ul><li>It gets exactly the permissions of your role, no more.</li>
<li>It only sees your restaurant's data.</li></ul></div>
{err}
<form method="post" action="{action}" autocomplete="on">
  <input type="hidden" name="request" value="{html.escape(request_id)}">
  <label for="mobile">Mobile number</label>
  <input id="mobile" name="mobile_no" value="{html.escape(mobile_no)}" required autofocus
         inputmode="tel" autocomplete="username">
  <label for="pw">Password</label>
  <input id="pw" name="password" type="password" required autocomplete="current-password">
  <div class="row">
    <button class="secondary" name="action" value="deny" formnovalidate>Cancel</button>
    <button class="primary" name="action" value="allow">Sign in &amp; allow</button>
  </div>
</form>
<span class="foot">Your password goes only to StockPilot. The AI app never sees it,
and you can revoke its access at any time.</span>"""


def expired(msg: str = "This sign-in link has expired or was already used.") -> str:
    return f"""<h1>Link expired</h1><p class="sub">{html.escape(msg)}</p>
<p>Go back to your AI app and connect again.</p>"""


def message(title: str, body_html: str) -> str:
    return f'<h1>{html.escape(title)}</h1><p class="sub">{body_html}</p>'
