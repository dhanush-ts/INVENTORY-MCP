"""End-to-end: real MCP server + real StockPilot API + real OAuth 2.1 flow."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import secrets
import time
from urllib.parse import parse_qs, urlencode, urlparse

import httpx
import pytest
from fastmcp.exceptions import ToolError
from fastmcp.utilities.authorization import AuthContext

from .conftest import BACKEND, B, PASSWORD, USERS, api_login, browser_login, data, sql


# ------------------------------------------------- the RBAC contract, computed
def all_tools():
    """Every registered tool with its auth checks (auth filtering skipped)."""
    from fastmcp.server.context import _current_transport

    from stockpilot_mcp.config import Settings
    from stockpilot_mcp.server import create_server

    async def collect(tmp):
        server = create_server(Settings(db_path=tmp), local=False)
        token = _current_transport.set("stdio")   # stdio = list everything
        try:
            return list(await server.list_tools(run_middleware=False))
        finally:
            _current_transport.reset(token)

    import tempfile
    from pathlib import Path
    return asyncio.run(collect(Path(tempfile.mkdtemp()) / "t.sqlite3"))


def expected_visible(role: str, matrix: dict) -> set[str]:
    """Which tools a user with this live permission matrix should see."""
    from fastmcp.server.auth import AccessToken

    from stockpilot_mcp.auth.permissions import compact

    token = AccessToken(token="x", client_id="x", scopes=["stockpilot"],
                        claims={"grant_id": "g", "role": role, "permissions": compact(matrix)})
    visible = set()
    for tool in ALL_TOOLS:
        checks = tool.auth if isinstance(tool.auth, list) else [tool.auth] if tool.auth else []
        if all(check(AuthContext(token=token, component=tool)) for check in checks):
            visible.add(tool.name)
    return visible


ALL_TOOLS = all_tools()


def matrix_of(user: str) -> dict:
    token = api_login(user)
    return httpx.get(f"{BACKEND}/api/auth/permissions/", headers={"Authorization": f"Bearer {token}"},
                     timeout=10).json()


# ---------------------------------------------------------------- discovery
def test_health_and_discovery(mcp_server):
    assert httpx.get(f"{mcp_server.url}/health").json()["status"] == "ok"
    r = httpx.post(f"{mcp_server.url}/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "ping"},
                   headers={"accept": "application/json, text/event-stream"})
    assert r.status_code == 401
    assert "resource_metadata=" in r.headers["www-authenticate"]
    prm = httpx.get(f"{mcp_server.url}/.well-known/oauth-protected-resource/mcp").json()
    assert prm["resource"].rstrip("/") == f"{mcp_server.url}/mcp"
    asm = httpx.get(f"{mcp_server.url}/.well-known/oauth-authorization-server").json()
    for key in ("authorization_endpoint", "token_endpoint", "registration_endpoint", "revocation_endpoint"):
        assert key in asm
    assert asm["code_challenge_methods_supported"] == ["S256"]


# ------------------------------------------------------------- raw OAuth helpers
REDIRECT = "http://localhost:53682/callback"


def _register(base: str) -> dict:
    r = httpx.post(f"{base}/register", json={
        "client_name": "raw-e2e", "redirect_uris": [REDIRECT],
        "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"],
        "token_endpoint_auth_method": "none"})
    assert r.status_code == 201, r.text
    return r.json()


def _authorize_url(base: str, client: dict) -> tuple[str, str, str]:
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(8)
    url = f"{base}/authorize?" + urlencode({
        "response_type": "code", "client_id": client["client_id"], "redirect_uri": REDIRECT,
        "code_challenge": challenge, "code_challenge_method": "S256", "state": state,
        "scope": "stockpilot", "resource": f"{base}/mcp"})
    return url, verifier, state


def _token(base: str, client: dict, **form) -> httpx.Response:
    return httpx.post(f"{base}/token", data={"client_id": client["client_id"], **form})


def _raw_login(base: str, user: str = "manager") -> tuple[dict, dict]:
    client = _register(base)
    url, verifier, state = _authorize_url(base, client)
    callback = browser_login(url, user)
    q = parse_qs(urlparse(callback).query)
    assert q["state"] == [state]
    r = _token(base, client, grant_type="authorization_code", code=q["code"][0],
               redirect_uri=REDIRECT, code_verifier=verifier)
    assert r.status_code == 200, r.text
    return client, r.json()


def _rejected(r: httpx.Response) -> bool:
    """RFC 6749 rejection: the error code is the contract (FastMCP answers 400 or 401)."""
    return r.status_code in (400, 401) and r.json().get("error") == "invalid_grant"


INIT = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "raw-e2e", "version": "0"}}


def _authorized(base: str, token: str) -> bool:
    """Does the MCP endpoint accept this bearer token? (initialize needs no session)"""
    r = _mcp(base, token, "initialize", INIT)
    assert r.status_code in (200, 401), r.text
    return r.status_code == 200


def _mcp(base: str, token: str, method: str, params: dict | None = None) -> httpx.Response:
    return httpx.post(f"{base}/mcp", headers={"authorization": f"Bearer {token}",
                                             "accept": "application/json, text/event-stream"},
                      json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}})


# ---------------------------------------------------------------- OAuth 2.1
class TestOAuth:
    def test_pkce_is_enforced(self, mcp_server):
        client = _register(mcp_server.url)
        url, _verifier, _ = _authorize_url(mcp_server.url, client)
        code = parse_qs(urlparse(browser_login(url, "supervisor")).query)["code"][0]
        r = _token(mcp_server.url, client, grant_type="authorization_code", code=code,
                   redirect_uri=REDIRECT, code_verifier="wrong-" + secrets.token_urlsafe(40))
        assert _rejected(r)

    def test_code_is_single_use(self, mcp_server):
        client = _register(mcp_server.url)
        url, verifier, _ = _authorize_url(mcp_server.url, client)
        code = parse_qs(urlparse(browser_login(url, "cook")).query)["code"][0]
        form = dict(grant_type="authorization_code", code=code, redirect_uri=REDIRECT, code_verifier=verifier)
        assert _token(mcp_server.url, client, **form).status_code == 200
        assert _rejected(_token(mcp_server.url, client, **form))

    def test_refresh_token_rotation(self, mcp_server):
        client, tokens = _raw_login(mcp_server.url)
        r = _token(mcp_server.url, client, grant_type="refresh_token", refresh_token=tokens["refresh_token"])
        assert r.status_code == 200
        new = r.json()
        assert new["refresh_token"] != tokens["refresh_token"]
        # the old refresh token and the old access token are dead
        assert _rejected(_token(mcp_server.url, client, grant_type="refresh_token",
                                refresh_token=tokens["refresh_token"]))
        assert not _authorized(mcp_server.url, tokens["access_token"])
        assert _authorized(mcp_server.url, new["access_token"])

    def test_revocation(self, mcp_server):
        client, tokens = _raw_login(mcp_server.url)
        # the MCP SDK (2.3) requires the client_secret field even for public clients: send it empty
        r = httpx.post(f"{mcp_server.url}/revoke", data={"client_id": client["client_id"], "client_secret": "",
                                                         "token": tokens["access_token"]})
        assert r.status_code == 200
        assert not _authorized(mcp_server.url, tokens["access_token"])

    def test_tokens_are_opaque_and_stored_hashed(self, mcp_server):
        _client, tokens = _raw_login(mcp_server.url)
        assert tokens["access_token"].startswith("spk_at_") and "." not in tokens["access_token"]
        import sqlite3
        con = sqlite3.connect(mcp_server.env["STOCKPILOT_MCP_DB_PATH"])
        stored = [r[0] for r in con.execute("SELECT token_hash FROM tokens")]
        jwts = [r[0] for r in con.execute("SELECT backend_jwt FROM grants")]
        con.close()
        assert tokens["access_token"] not in stored
        assert hashlib.sha256(tokens["access_token"].encode()).hexdigest() in stored
        assert all(not bytes(j).startswith(b"eyJ") for j in jwts)   # API tokens encrypted at rest


class TestSignInPage:
    def _open(self, base):
        client = _register(base)
        url, _, state = _authorize_url(base, client)
        http = httpx.Client(follow_redirects=False, timeout=10)
        login_url = http.get(url).headers["location"]
        page = http.get(login_url)
        import re
        rid = re.search(r'name="request" value="([^"]+)"', page.text).group(1)
        return http, login_url.split("?")[0], rid, page, state

    def test_hardened_headers(self, mcp_server):
        http, _, _, page, _ = self._open(mcp_server.url)
        assert page.headers["x-frame-options"] == "DENY"
        assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
        assert page.headers["cache-control"] == "no-store"

    def test_wrong_password_and_lockout(self, mcp_server):
        http, url, rid, _, _ = self._open(mcp_server.url)
        # an unknown number: the per-sign-in lockout must kick in without locking a real account
        codes = [http.post(url, data={"request": rid, "mobile_no": "5550000000", "password": f"bad{i}",
                                      "action": "allow"}).status_code for i in range(6)]
        assert codes[0] == 401 and codes[-1] == 429

    def test_deny_returns_access_denied(self, mcp_server):
        http, url, rid, _, state = self._open(mcp_server.url)
        r = http.post(url, data={"request": rid, "action": "deny"})
        q = parse_qs(urlparse(r.headers["location"]).query)
        assert q["error"] == ["access_denied"] and q["state"] == [state]

    def test_password_never_reaches_the_client(self, mcp_server):
        client = _register(mcp_server.url)
        url, _, _ = _authorize_url(mcp_server.url, client)
        callback = browser_login(url, "cashier")
        assert PASSWORD not in callback and USERS["cashier"] not in callback


# ------------------------------------------------- dynamic RBAC -> tool list
ROLE_USERS = ["owner", "manager", "supervisor", "cashier", "cook"]


@pytest.mark.parametrize("user", ROLE_USERS)
async def test_tool_list_matches_live_permission_matrix(connect, user):
    """For every role, the tools the AI sees are exactly those its RBAC matrix grants."""
    async with connect(user) as c:
        me = data(await c.call_tool("whoami"))
        names = {t.name for t in await c.list_tools()}
    assert me["role"] == (user if user != "owner" else "owner")
    assert names == expected_visible(me["role"], matrix_of(user))


async def test_roles_see_different_toolsets(connect):
    async with connect("cashier") as c:
        cashier = {t.name for t in await c.list_tools()}
    async with connect("owner") as c:
        owner = {t.name for t in await c.list_tools()}
    async with connect("cook") as c:
        cook = {t.name for t in await c.list_tools()}
    assert "place_order" in cashier and "place_order" not in owner      # owners don't take orders
    assert {"use_branch", "add_branch", "set_pay_rate", "forecast_purchase_order"} <= owner
    assert not ({"generate_roster", "set_pay_rate", "add_employee"} & cashier)
    assert "list_menu" not in cook and "my_shifts" in cook
    assert "my_shifts" not in owner                                     # owners don't work shifts


async def test_hidden_tool_cannot_be_called(connect):
    async with connect("cook") as c:
        with pytest.raises(ToolError):
            await c.call_tool("set_pay_rate", {"role": "cook", "pay_per_hour": 99})


async def test_rbac_change_reaches_the_ai_live(connect):
    """Remove a permission from the supervisor role in the database: within the cache
    TTL the supervisor's AI loses the tool, and calling it is refused by the API."""
    perm = sql("SELECT id FROM authentication_permission WHERE functionality = 3 AND type = 4")[0][0]  # raw_material.create
    role = sql("SELECT id FROM authentication_role WHERE employee_type = 2")[0][0]                      # supervisor
    async with connect("supervisor") as c:
        assert "add_raw_material" in {t.name for t in await c.list_tools()}
        sql("DELETE FROM authentication_role_permissions WHERE role_id = ? AND permission_id = ?", (role, perm))
        try:
            await asyncio.sleep(1.5)
            assert "add_raw_material" not in {t.name for t in await c.list_tools()}
        finally:
            sql("INSERT INTO authentication_role_permissions (role_id, permission_id) VALUES (?, ?)", (role, perm))
        await asyncio.sleep(1.5)
        assert "add_raw_material" in {t.name for t in await c.list_tools()}


# ------------------------------------------------------- acting as the user
async def test_tools_act_as_the_user(connect):
    async with connect("manager") as c:
        me = data(await c.call_tool("whoami"))
        assert me["role"] == "manager" and me["branch"]
        assert data(await c.call_tool("list_raw_materials"))
        assert isinstance(data(await c.call_tool("stock_summary")), list)
        roster = data(await c.call_tool("get_roster", {"day": "today"}))
        assert isinstance(roster, list)


async def test_owner_switches_branches(connect):
    async with connect("owner") as c:
        branches = data(await c.call_tool("list_branches"))["branches"]
        assert len(branches) >= 2
        second = branches[1]["id"]
        assert data(await c.call_tool("use_branch", {"branch_id": second}))["active_branch"]["id"] == second
        assert data(await c.call_tool("whoami"))["active_branch"]["id"] == second
        with pytest.raises(ToolError, match="isn't one of your branches"):
            await c.call_tool("use_branch", {"branch_id": B["branch"]})


async def test_other_tenants_data_is_not_found(connect):
    async with connect("manager") as c:
        with pytest.raises(ToolError, match="Not found"):
            await c.call_tool("scan_qr_code", {"qr_id": B["qr_code"]})
        with pytest.raises(ToolError, match="Not found"):
            await c.call_tool("machine_history", {"machine_id": B["machine"]})


async def test_generate_roster_end_to_end(connect):
    async with connect("manager") as c:
        shifts = data(await c.call_tool("list_shifts"))
        weekday = shifts[0]["day"]
        from datetime import date, timedelta
        d = date.today() + timedelta(weeks=5)
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        d += timedelta(days=(days.index(weekday) - d.weekday()) % 7)
        try:
            await c.call_tool("clear_roster", {"day": d.isoformat()})
            result = data(await c.call_tool("generate_roster", {"day": d.isoformat()}))
            assert result["roster"] and "total_estimated_cost" in result
            again = data(await c.call_tool("get_roster", {"day": d.isoformat()}))
            assert [s["shift"]["id"] for s in again] == [s["shift"]["id"] for s in result["roster"]]
        finally:
            await c.call_tool("clear_roster", {"day": d.isoformat()})


def test_password_change_cuts_off_the_ai(mcp_server):
    """Changing the password in the web app revokes the AI's access: the API rejects
    the old session, and the MCP server then revokes the whole grant."""
    _client, tokens = _raw_login(mcp_server.url, "b_cook")
    assert _authorized(mcp_server.url, tokens["access_token"])
    api_token = api_login("b_cook")
    r = httpx.patch(f"{BACKEND}/api/auth/change-password/", headers={"Authorization": f"Bearer {api_token}"},
                    json={"current_password": PASSWORD, "new_password": "Brand-New-Pass-42"})
    assert r.status_code == 200
    try:
        time.sleep(1.5)   # permission cache TTL in tests (30 s by default)
        assert not _authorized(mcp_server.url, tokens["access_token"])
    finally:
        httpx.patch(f"{BACKEND}/api/auth/change-password/", headers={"Authorization": f"Bearer {r.json()['token']}"},
                    json={"current_password": "Brand-New-Pass-42", "new_password": PASSWORD})


def test_audit_log_has_no_personal_data(mcp_server):
    log = mcp_server.log_path.read_text(errors="ignore")
    assert "tool=whoami actor=" in log
    for user in ("owner", "manager", "cashier", "cook", "supervisor"):
        assert USERS[user] not in log, "phone numbers must never be logged"
    assert PASSWORD not in log
