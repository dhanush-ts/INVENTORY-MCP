"""Local (stdio) mode, as Claude Desktop runs it: the server is a child process,
and the user signs in from the chat via the `login` tool.

stdio has no per-request auth in MCP, so FastMCP skips the tools' own auth
checks there; LocalIdentityMiddleware re-applies them. These tests prove it."""

from __future__ import annotations

import asyncio
import os
import re
import sys

import httpx
import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport
from fastmcp.exceptions import ToolError

from .conftest import BACKEND, PASSWORD, USERS, backend_up, data


@pytest.fixture
def local_client(tmp_path):
    if not backend_up():
        pytest.skip(f"StockPilot test backend not reachable at {BACKEND}")

    def make(db_name: str = "local.sqlite3") -> Client:
        env = {
            **os.environ,
            "STOCKPILOT_MCP_BACKEND_URL": BACKEND,
            "STOCKPILOT_MCP_DB_PATH": str(tmp_path / db_name),
            "STOCKPILOT_MCP_OPEN_BROWSER": "false",       # the test plays the browser
            "STOCKPILOT_MCP_LOGIN_WAIT_SECONDS": "30",
            "STOCKPILOT_MCP_DOWNLOAD_DIR": str(tmp_path / "downloads"),
            "STOCKPILOT_MCP_PERMISSIONS_TTL": "1",
        }
        return Client(StdioTransport(sys.executable, ["-m", "stockpilot_mcp", "--stdio"], env=env))

    return make


def browser_sign_in(url: str, user: str, password: str = PASSWORD) -> httpx.Response:
    """What the human does on the page the `login` tool opened."""
    with httpx.Client(timeout=15) as http:
        page = http.get(url)
        assert page.status_code == 200 and "Sign in to continue" in page.text
        request_id = re.search(r'name="request" value="([^"]+)"', page.text).group(1)
        return http.post(url.split("?")[0], data={"request": request_id, "mobile_no": USERS[user],
                                                  "password": password, "action": "allow"})


async def _login_url(c: Client) -> str:
    for _ in range(100):
        url = data(await c.call_tool("login_status")).get("login_url")
        if url:
            return url
        await asyncio.sleep(0.1)
    raise AssertionError("login never produced a sign-in page")


async def chat_login(c: Client, user: str) -> dict:
    """User: 'log me in'. The login tool waits while the 'browser' signs in."""
    login_call = asyncio.create_task(c.call_tool("login"))
    url = await _login_url(c)
    assert url.startswith("http://127.0.0.1:"), "the sign-in page must only listen on loopback"
    r = await asyncio.to_thread(browser_sign_in, url, user)
    assert r.status_code == 200 and "signed in" in r.text.lower()
    return data(await login_call)


async def test_before_login_tools_explain_how_to_sign_in(local_client):
    async with local_client() as c:
        names = {t.name for t in await c.list_tools()}
        assert {"login", "login_status", "whoami", "generate_roster"} <= names
        with pytest.raises(ToolError, match="login"):
            await c.call_tool("whoami")
        assert data(await c.call_tool("login_status"))["signed_in"] is False


async def test_login_from_chat_then_tools_are_filtered_by_permissions(local_client):
    async with local_client() as c:
        before = {t.name for t in await c.list_tools()}
        result = await chat_login(c, "cashier")
        assert result["signed_in"] is True and result["role"] == "cashier"

        me = data(await c.call_tool("whoami"))
        assert me["role"] == "cashier"
        assert USERS["cashier"] not in str(me), "the phone number is never echoed back to the AI"

        names = {t.name for t in await c.list_tools()}
        assert {"place_order", "list_menu", "my_shifts"} <= names
        assert not names & {"generate_roster", "set_pay_rate", "add_employee", "use_branch"}
        assert len(names) < len(before)

        # stdio skips FastMCP's own auth: the middleware must still refuse hidden tools
        with pytest.raises(ToolError, match="isn't available to your role"):
            await c.call_tool("set_pay_rate", {"role": "cook", "pay_per_hour": 99})

        again = data(await c.call_tool("login"))
        assert "Already signed in" in again["detail"]


async def test_login_survives_restart_and_sign_out_works(local_client):
    async with local_client("persist.sqlite3") as c:
        await chat_login(c, "cook")
    async with local_client("persist.sqlite3") as c:       # Claude Desktop restarted
        assert data(await c.call_tool("whoami"))["role"] == "cook"
        await c.call_tool("sign_out")
        with pytest.raises(ToolError, match="login"):
            await c.call_tool("whoami")


async def test_wrong_password_then_cancel(local_client):
    async with local_client() as c:
        login_call = asyncio.create_task(c.call_tool("login"))
        url = await _login_url(c)
        with httpx.Client(timeout=15) as http:
            rid = re.search(r'name="request" value="([^"]+)"', http.get(url).text).group(1)
            bad = http.post(url.split("?")[0], data={"request": rid, "mobile_no": "5550000001",
                                                     "password": "wrong", "action": "allow"})
            assert bad.status_code == 401 and "Wrong mobile number or password" in bad.text
            http.post(url.split("?")[0], data={"request": rid, "action": "deny"})
        result = data(await login_call)
        assert result["signed_in"] is False and "cancelled" in result["detail"]


async def test_owner_gets_owner_tools_and_prompts(local_client):
    async with local_client() as c:
        await chat_login(c, "owner")
        names = {t.name for t in await c.list_tools()}
        assert {"use_branch", "add_branch", "generate_roster", "forecast_purchase_order"} <= names
        assert "place_order" not in names
        prompts = {p.name for p in await c.list_prompts()}
        assert {"morning_briefing", "weekly_purchase_plan", "plan_next_week_roster"} <= prompts
        assert "my_week" not in prompts          # owners don't work shifts
