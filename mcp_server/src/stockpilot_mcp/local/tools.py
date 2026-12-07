"""`login` / `login_status`: sign in from inside the chat (local mode only)."""

from __future__ import annotations

import asyncio
import logging
import webbrowser
from typing import Any

from fastmcp import Context
from mcp import types as mcp_types

from ..config import Settings
from ..session import Services
from ..tools._common import READ, WRITE
from .login_server import LocalLoginServer

log = logging.getLogger(__name__)


def register(mcp, svc: Services, settings: Settings, login_server: LocalLoginServer) -> None:
    state: dict[str, Any] = {"pending": None}

    async def _signed_in() -> dict | None:
        grant = await svc.store.get_local_grant()
        if grant is None:
            return None
        return {"signed_in": True, "name": grant.user_name, "role": grant.user_type, "user_id": grant.user_id}

    async def _announce(ctx: Context) -> None:
        # Tell the client the tool list changed: it is now filtered by this user's permissions.
        try:
            await ctx.send_notification(mcp_types.ToolListChangedNotification())
        except Exception:
            pass  # older clients: tools still work, and every call is permission-checked

    @mcp.tool(annotations=WRITE, tags={"account"})
    async def login(ctx: Context) -> Any:
        """Sign in to StockPilot. Opens a StockPilot sign-in page in the user's browser
        and waits for them to finish. Call this when the user asks to log in, or when
        another tool says they are not signed in. The password is typed in the browser,
        never in the chat: do not ask the user for it."""
        already = await _signed_in()
        if already:
            return {**already, "detail": f"Already signed in as {already['name']} ({already['role']}). "
                                         "Use sign_out first to switch accounts."}

        await login_server.ensure_started()
        pending = login_server.new_request()
        state["pending"] = pending
        url = login_server.url_for(pending)
        log.info("StockPilot sign-in page: %s", url)  # visible in Claude Desktop's MCP log
        opened = settings.open_browser and await asyncio.to_thread(webbrowser.open, url)

        try:
            await asyncio.wait_for(pending.done.wait(), timeout=settings.login_wait_seconds)
        except asyncio.TimeoutError:
            return {
                "signed_in": False,
                "login_url": url,
                "detail": ("A sign-in page was opened in the browser. " if opened else
                           "Open this link to sign in: ") + url +
                          "  After signing in, call login_status to confirm.",
            }

        if pending.cancelled or pending.grant is None:
            return {"signed_in": False, "detail": "Sign-in was cancelled."}
        await _announce(ctx)
        g = pending.grant
        return {"signed_in": True, "name": g.user_name, "role": g.user_type, "user_id": g.user_id,
                "detail": f"Signed in as {g.user_name} ({g.user_type})."}

    @mcp.tool(annotations=READ, tags={"account"})
    async def login_status(ctx: Context) -> Any:
        """Check whether the user is signed in to StockPilot (e.g. after finishing the
        browser sign-in that `login` opened)."""
        me = await _signed_in()
        if me:
            pending = state.get("pending")
            if pending is not None and pending.done.is_set():
                state["pending"] = None
                await _announce(ctx)
            return me
        pending = state.get("pending")
        if pending is not None and not pending.done.is_set():
            return {"signed_in": False, "detail": "Waiting for the browser sign-in to finish.",
                    "login_url": login_server.url_for(pending)}
        return {"signed_in": False, "detail": "Not signed in. Call login to sign in."}
