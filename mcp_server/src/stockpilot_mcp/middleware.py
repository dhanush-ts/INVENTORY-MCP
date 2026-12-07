"""Cross-cutting behaviour applied to every tool call."""

from __future__ import annotations

import hashlib
import json
import logging
import time

from fastmcp.server.middleware import Middleware, MiddlewareContext
from fastmcp.tools.base import ToolResult
from mcp import types as mcp_types
from mcp.types import TextContent

from .session import current_user

log = logging.getLogger("stockpilot_mcp.audit")


class NeverEmptyResult(Middleware):
    """FastMCP turns an empty list into *zero* content blocks, so the model sees
    nothing at all. Always return at least an explicit "[]" so every client
    (Claude, ChatGPT, ...) can tell "no results" apart from "tool broke"."""

    async def on_call_tool(self, context: MiddlewareContext, call_next) -> ToolResult:
        result = await call_next(context)
        if not result.content and result.structured_content is None:
            result.content = [TextContent(type="text", text="[]")]
        return result


class AuditLog(Middleware):
    """One line per tool call: who (role + account id, never a phone number or
    name), what, how long, ok/error. Arguments are not logged: they can hold
    personal data."""

    async def on_call_tool(self, context: MiddlewareContext, call_next) -> ToolResult:
        start = time.perf_counter()
        tool = context.message.name
        try:
            who = current_user()
            actor = f"{who.role}:{who.user_id}"
        except Exception:
            actor = "anonymous"
        try:
            result = await call_next(context)
        except Exception as exc:
            log.info("tool=%s actor=%s status=error(%s) ms=%.0f", tool, actor,
                     type(exc).__name__, (time.perf_counter() - start) * 1000)
            raise
        log.info("tool=%s actor=%s status=ok ms=%.0f", tool, actor,
                 (time.perf_counter() - start) * 1000)
        return result


class PermissionWatch(Middleware):
    """Dynamic RBAC, live: if an admin changes the user's role while the AI session is
    open, the next tool call notices the new permission matrix and sends
    `notifications/tools/list_changed`, so the client re-reads the (re-filtered)
    tool list without reconnecting."""

    def __init__(self):
        self._seen: dict[str, str] = {}

    async def on_call_tool(self, context: MiddlewareContext, call_next) -> ToolResult:
        result = await call_next(context)
        try:
            user = current_user()
        except Exception:
            return result
        digest = hashlib.sha256(json.dumps(user.permissions, sort_keys=True).encode()).hexdigest()
        previous = self._seen.get(user.grant_id)
        self._seen[user.grant_id] = digest
        if previous is not None and previous != digest and context.fastmcp_context is not None:
            log.info("permissions changed for %s:%s, notifying client", user.role, user.user_id)
            try:
                await context.fastmcp_context.send_notification(mcp_types.ToolListChangedNotification())
            except Exception:
                pass
        return result
