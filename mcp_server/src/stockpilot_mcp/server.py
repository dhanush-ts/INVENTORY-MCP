"""Composition root: build the FastMCP server and wire every piece together.

    Settings ─► OAuthStore ─► PermissionCache ─► StockPilotOAuthProvider ─► FastMCP(auth=...)
                    │               │                                          │
                    └──► Services ◄─┴── BackendClient                          ├── /login (browser popup)
                            │                                                  ├── tools  (tools/*.py)
                            └──► Api (calls StockPilot as the user)            ├── prompts
                                                                               └── /health
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

from . import __version__, prompts
from .auth import OAuthStore, PermissionCache, StockPilotOAuthProvider
from .auth.login_page import register_login_routes
from .backend import BackendClient
from .config import Settings, get_settings
from .local import tools as local_tools
from .local.identity import LocalIdentityMiddleware
from .local.login_server import LocalLoginServer
from .middleware import AuditLog, NeverEmptyResult, PermissionWatch
from .session import Api, Services
from .tools import register_all

INSTRUCTIONS = """\
StockPilot runs restaurant operations for multi-branch restaurant groups: inventory
tracked by QR-labelled boxes (FIFO), kitchen machines, staff shifts with an
automatic roster builder, orders, and sales/purchase forecasts.

Every tool acts as the signed-in user. Roles are dynamic: owner, manager,
supervisor, cashier, cook, each with its own permission set, so you only see the
tools this user's role allows. Data is limited to the user's restaurant.

Start with `whoami` (role, branch, what they can do). Owners manage several
branches: `list_branches` then `use_branch`, or pass branch_id to a tool.
If a tool says the user is not signed in and a `login` tool exists, call `login`: it
opens a sign-in page in the browser. Never ask for the password in the chat.
Dates are YYYY-MM-DD, times HH:MM (24 h). Weekdays are Monday..Sunday.
"""


def create_server(settings: Settings | None = None, *, local: bool = False) -> FastMCP:
    """local=False: HTTP server with OAuth (ChatGPT, Claude connectors, Cursor, remote clients).
    local=True : stdio server for Claude Desktop; sign-in is triggered from the chat
                 with the `login` tool (see stockpilot_mcp/local/)."""
    settings = settings or get_settings()

    store = OAuthStore(settings.db_path, settings.secret_key)
    backend = BackendClient(settings.backend_url, settings.backend_timeout)
    permissions = PermissionCache(store, backend, settings.permissions_ttl)
    services = Services(store=store, backend=backend, permissions=permissions,
                        backend_url=settings.backend_url, local=local, download_dir=settings.download_dir)
    provider = None if local else StockPilotOAuthProvider(settings, store, permissions)
    login_server = LocalLoginServer(store, backend) if local else None

    @asynccontextmanager
    async def lifespan(_server):
        await store.purge_expired()
        try:
            yield
        finally:
            if login_server:
                await login_server.stop()
            await backend.aclose()

    middleware = [AuditLog(), PermissionWatch(), NeverEmptyResult()]
    if local:
        # must run first: it establishes who the caller is for everything after it
        middleware.insert(0, LocalIdentityMiddleware(store, permissions))

    mcp = FastMCP(
        name="StockPilot",
        instructions=INSTRUCTIONS,
        version=__version__,
        auth=provider,
        lifespan=lifespan,
        mask_error_details=True,  # unexpected exceptions don't leak internals to the AI
        middleware=middleware,
    )

    if local:
        local_tools.register(mcp, services, settings, login_server)
    else:
        register_login_routes(mcp, provider, backend)
    register_all(mcp, services, Api(services))
    prompts.register(mcp)

    @mcp.custom_route("/health", methods=["GET"], include_in_schema=False)
    async def health(_request: Request) -> JSONResponse:
        return JSONResponse({"status": "ok", "service": "stockpilot-mcp", "version": __version__})

    return mcp
