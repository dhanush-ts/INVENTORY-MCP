"""E2E fixtures: run the real MCP server as a subprocess against the running StockPilot
test backend (backend/devtools/run_test_backend.py), and sign in through the real
OAuth flow with a scripted "browser".

Accounts come from backend/devtools/test_accounts.env (git-ignored); the second,
synthetic tenant from backend/devtools/.test_backend.json (written by the harness).
"""

from __future__ import annotations

import json
import os
import re
import socket
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastmcp import Client
from fastmcp.client.auth import OAuth
from key_value.aio.stores.memory import MemoryStore
from mcp.shared.auth import AuthorizationCodeResult

DEVTOOLS = Path(__file__).resolve().parents[2] / "backend" / "devtools"


def _env_file(path: Path) -> dict:
    if not path.exists():
        return {}
    pairs = (line.partition("=") for line in path.read_text(encoding="utf-8").splitlines())
    return {k.strip(): v.strip() for k, sep, v in pairs if sep and not k.strip().startswith("#")}


ACC = _env_file(DEVTOOLS / "test_accounts.env")
HARNESS = json.loads((DEVTOOLS / ".test_backend.json").read_text()) if (DEVTOOLS / ".test_backend.json").exists() else {}
B = HARNESS.get("tenant_b", {})
BACKEND = os.environ.get("E2E_BACKEND_URL", f"http://127.0.0.1:{HARNESS.get('port', 8765)}")
PASSWORD = ACC.get("TEST_PASSWORD", "")
USERS = {role: ACC.get(f"TEST_{role.upper()}", "") for role in ("owner", "manager", "supervisor", "cashier", "cook")}
USERS["b_cook"] = B.get("cook_mobile", "")
USERS["b_owner"] = B.get("owner_mobile", "")


def sql(statement: str, params=()) -> list:
    """Edit the test backend's DB copy (e.g. change a role's permissions)."""
    con = sqlite3.connect(HARNESS["db_path"], timeout=10)
    try:
        rows = con.execute(statement, params).fetchall()
        con.commit()
        return rows
    finally:
        con.close()


def api_login(user: str, password: str = PASSWORD) -> str:
    r = httpx.post(f"{BACKEND}/api/auth/login/", json={"mobile_no": USERS[user], "password": password}, timeout=10)
    r.raise_for_status()
    return r.json()["token"]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def backend_up() -> bool:
    try:
        httpx.post(f"{BACKEND}/api/auth/login/", json={}, timeout=3)
        return bool(PASSWORD and HARNESS)
    except httpx.HTTPError:
        return False


class McpServerProcess:
    def __init__(self, tmp: Path):
        self.port = _free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        self.env = {
            **os.environ,
            "STOCKPILOT_MCP_BACKEND_URL": BACKEND,
            "STOCKPILOT_MCP_PUBLIC_URL": self.url,
            "STOCKPILOT_MCP_HOST": "127.0.0.1",
            "STOCKPILOT_MCP_PORT": str(self.port),
            "STOCKPILOT_MCP_DB_PATH": str(tmp / "oauth.sqlite3"),
            "STOCKPILOT_MCP_PERMISSIONS_TTL": "1",   # so the live-RBAC test doesn't wait long
            "FASTMCP_SHOW_SERVER_BANNER": "false",
        }
        self.proc: subprocess.Popen | None = None
        self.log_path = tmp / "server.log"

    def start(self):
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "stockpilot_mcp"],
            env=self.env,
            # a file, not a PIPE: an unread pipe fills up and freezes the server
            stdout=open(self.log_path, "ab"),
            stderr=subprocess.STDOUT,
        )
        for _ in range(100):
            try:
                if httpx.get(f"{self.url}/health", timeout=1).status_code == 200:
                    return
            except httpx.HTTPError:
                time.sleep(0.2)
        self.stop()
        raise RuntimeError("MCP server did not start: " + self.log_path.read_text(errors="ignore")[-2000:])

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()


@pytest.fixture(scope="session")
def mcp_server(tmp_path_factory):
    if not backend_up():
        pytest.skip(f"StockPilot test backend not reachable at {BACKEND} (run backend/devtools/run_test_backend.py)")
    server = McpServerProcess(tmp_path_factory.mktemp("mcp"))
    server.start()
    yield server
    server.stop()


def browser_login(authorization_url: str, user: str, password: str = PASSWORD) -> str:
    """Do what the human does in the popup. Returns the final redirect URL
    (the client's callback with ?code=...&state=...)."""
    with httpx.Client(follow_redirects=False, timeout=15) as http:
        r = http.get(authorization_url)
        assert r.status_code in (302, 307), r.text
        login_url = r.headers["location"]
        page = http.get(login_url)
        assert page.status_code == 200 and "Sign in to continue" in page.text
        request_id = re.search(r'name="request" value="([^"]+)"', page.text).group(1)
        r = http.post(login_url.split("?")[0], data={"request": request_id, "mobile_no": USERS[user],
                                                     "password": password, "action": "allow"})
        assert r.status_code == 302, f"login failed: {r.status_code} {r.text[:300]}"
        return r.headers["location"]


class HeadlessOAuth(OAuth):
    """FastMCP's real OAuth client, but the 'browser' step is scripted."""

    def __init__(self, user: str, **kw):
        super().__init__(client_name=f"e2e-{user}", **kw)
        self.logins = 0
        self._user = user
        self._result: AuthorizationCodeResult | None = None
        self.redirects: list[str] = []

    async def redirect_handler(self, authorization_url: str) -> None:
        import anyio

        callback = await anyio.to_thread.run_sync(browser_login, authorization_url, self._user)
        self.logins += 1
        self.redirects.append(callback)
        q = parse_qs(urlparse(callback).query)
        self._result = AuthorizationCodeResult(code=q["code"][0], state=q.get("state", [None])[0])

    async def callback_handler(self) -> AuthorizationCodeResult:
        assert self._result is not None
        return self._result


@pytest.fixture(scope="session")
def token_stores():
    """One token store per user for the whole run, like a real client keeps its
    tokens: each user signs in through the browser once, later connections reuse
    or refresh the tokens. (Signing in on every test would trip the API's
    per-account login throttle, which is working as intended.)"""
    return {}


@pytest.fixture
def connect(mcp_server, token_stores):
    """connect("cashier") -> an authenticated fastmcp.Client context manager.
    connect("cashier", fresh=True) forces a new browser sign-in."""

    def _connect(user: str, fresh: bool = False) -> Client:
        store = MemoryStore() if fresh else token_stores.setdefault(user, MemoryStore())
        auth = HeadlessOAuth(user, token_storage=store)
        client = Client(f"{mcp_server.url}/mcp", auth=auth)
        client.oauth = auth  # type: ignore[attr-defined]
        return client

    return _connect


def data(result):
    """Tool results are JSON (structured content) in every MCP client."""
    sc = result.structured_content
    if isinstance(sc, dict) and set(sc) == {"result"}:
        return sc["result"]
    if sc is not None:
        return sc
    return json.loads(result.content[0].text)
