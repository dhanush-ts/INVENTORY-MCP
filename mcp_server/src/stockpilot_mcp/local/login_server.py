"""A tiny private web server for signing in from local (stdio) mode.

In local mode Claude Desktop starts this MCP server as a child process and talks
to it over stdin/stdout, so there is no public URL and no OAuth redirect. When
you ask Claude to log in, the `login` tool starts this server on a random port
of 127.0.0.1 (only this computer can reach it), opens the browser at it, and
waits. It's the same pattern `gh auth login` and `gcloud auth login` use.

The page is the same StockPilot sign-in page the HTTP/OAuth mode serves, and the
credentials are checked by the same function (verify_credentials).
"""

from __future__ import annotations

import asyncio
import html
import logging
import secrets
import socket
import time
from dataclasses import dataclass, field
from types import SimpleNamespace

import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from ..auth.login_page import MAX_ATTEMPTS_PER_REQUEST, expired as _expired, form as _form, message as _message
from ..auth.login_page import page as _page, verify_credentials
from ..auth.store import Grant, OAuthStore
from ..backend import BackendClient

log = logging.getLogger(__name__)

LOCAL_CLIENT_ID = "local-desktop"
REQUEST_TTL = 10 * 60
_APP_INFO = SimpleNamespace(client_name="Claude (on this computer)", redirect_uris=[])


@dataclass
class PendingLogin:
    request_id: str
    expires_at: float
    done: asyncio.Event = field(default_factory=asyncio.Event)
    grant: Grant | None = None
    attempts: int = 0
    cancelled: bool = False


class LocalLoginServer:
    def __init__(self, store: OAuthStore, backend: BackendClient):
        self.store = store
        self.backend = backend
        self.pending: dict[str, PendingLogin] = {}
        self.port: int | None = None
        self._server: uvicorn.Server | None = None
        self._task: asyncio.Task | None = None

    # ----------------------------------------------------------- lifecycle
    async def ensure_started(self) -> None:
        if self._task and not self._task.done():
            return
        self.port = _free_port()
        app = Starlette(routes=[
            Route("/login", self._get, methods=["GET"]),
            Route("/login", self._post, methods=["POST"]),
        ])
        config = uvicorn.Config(
            app, host="127.0.0.1", port=self.port,
            # stdout is the MCP channel in stdio mode: uvicorn must never print to it
            log_config=None, access_log=False, log_level="warning",
        )
        self._server = uvicorn.Server(config)
        self._task = asyncio.create_task(self._server.serve())
        for _ in range(100):  # wait until it accepts connections
            if self._server.started:
                return
            await asyncio.sleep(0.05)
        raise RuntimeError("Local sign-in server did not start")

    async def stop(self) -> None:
        if self._server:
            self._server.should_exit = True
        if self._task:
            await asyncio.wait([self._task], timeout=5)

    def new_request(self) -> PendingLogin:
        # drop expired ones
        now = time.time()
        for rid in [r for r, p in self.pending.items() if p.expires_at < now]:
            self.pending.pop(rid)
        pending = PendingLogin(secrets.token_urlsafe(24), now + REQUEST_TTL)
        self.pending[pending.request_id] = pending
        return pending

    def url_for(self, pending: PendingLogin) -> str:
        return f"http://127.0.0.1:{self.port}/login?request={pending.request_id}"

    # -------------------------------------------------------------- routes
    def _lookup(self, request_id: str) -> PendingLogin | None:
        p = self.pending.get(request_id)
        if p is None or p.expires_at < time.time() or p.done.is_set():
            return None
        return p

    async def _get(self, request: Request) -> Response:
        if self._lookup(request.query_params.get("request", "")) is None:
            return _page(_expired("This sign-in link has expired or was already used. "
                                  "Ask Claude to log you in again."), 400)
        return _page(_form(request.query_params["request"], _APP_INFO))

    async def _post(self, request: Request) -> Response:
        form = await request.form()
        request_id = str(form.get("request", ""))
        pending = self._lookup(request_id)
        if pending is None:
            return _page(_expired("This sign-in link has expired or was already used. "
                                  "Ask Claude to log you in again."), 400)

        if form.get("action") == "deny":
            pending.cancelled = True
            pending.done.set()
            return _page(_message("Sign-in cancelled", "You can close this tab."))

        mobile_no = str(form.get("mobile_no", "")).strip()
        password = str(form.get("password", ""))

        pending.attempts += 1
        if pending.attempts > MAX_ATTEMPTS_PER_REQUEST:
            pending.cancelled = True
            pending.done.set()
            return _page(_expired("Too many failed attempts. Ask Claude to log you in again."), 429)

        outcome = await verify_credentials(self.backend, mobile_no, password)
        if isinstance(outcome, str):
            status = 429 if "Too many" in outcome else (400 if "Enter" in outcome else 401)
            return _page(_form(request_id, _APP_INFO, outcome, mobile_no), status)

        grant = await self.store.create_grant(LOCAL_CLIENT_ID, outcome.role, outcome.user_id, outcome.name,
                                              outcome.token, outcome.default_branch)
        await self.store.set_local_grant(grant.grant_id)
        pending.grant = grant
        pending.done.set()
        log.info("local login: %s:%s", outcome.role, outcome.user_id)
        return _page(_message(
            "You're signed in",
            f"Signed in as <strong>{html.escape(outcome.name)}</strong> ({html.escape(outcome.role)}). "
            "You can close this tab and go back to Claude.",
        ))


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]
