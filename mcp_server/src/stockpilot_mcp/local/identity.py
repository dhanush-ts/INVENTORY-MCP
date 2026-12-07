"""Who is signed in, for local (stdio) mode.

HTTP mode: every request carries an OAuth bearer token; FastMCP verifies it, puts
the user (with their live permission matrix) in the request context, and tools
read it with get_access_token().

Local mode: there is no token on the wire, Claude Desktop just pipes JSON-RPC over
stdin/stdout. So this middleware looks up "who signed in on this computer" (the
local_session row), fetches that user's permission matrix, and places an
equivalent AccessToken into the very same context variable. Every tool, and
current_user(), then works unchanged.

FastMCP skips per-tool `auth=` checks on stdio (it trusts the local machine), so we
apply them ourselves: tools/list is filtered by the permission matrix, and calling a
tool the role lacks is refused with a clear message. This re-applies the exact
same rules as HTTP mode.
"""

from __future__ import annotations

from fastmcp.exceptions import ToolError
from fastmcp.server.auth import AccessToken
from fastmcp.server.middleware import Middleware, MiddlewareContext
from fastmcp.utilities.authorization import AuthContext
from mcp.server.auth.middleware.auth_context import auth_context_var
from mcp.server.auth.middleware.bearer_auth import AuthenticatedUser

from ..auth.permissions import PermissionCache, claims_for
from ..auth.provider import SCOPE
from ..auth.store import OAuthStore
from .login_server import LOCAL_CLIENT_ID

# Tools usable before signing in.
PUBLIC_TOOLS = {"login", "login_status"}


def _checks(component) -> list:
    auth = getattr(component, "auth", None)
    if auth is None:
        return []
    return auth if isinstance(auth, list) else [auth]


def allowed(component, token: AccessToken) -> bool:
    ctx = AuthContext(token=token, component=component)
    return all(check(ctx) for check in _checks(component))


class LocalIdentityMiddleware(Middleware):
    def __init__(self, store: OAuthStore, permissions: PermissionCache):
        self.store = store
        self.permissions = permissions

    async def on_request(self, context: MiddlewareContext, call_next):
        grant = await self.store.get_local_grant()
        if grant is None:
            return await call_next(context)
        perms = await self.permissions.get(grant.grant_id)
        if perms is None:
            # API session expired or revoked (password changed): sign out locally,
            # so tools explain how to log in again instead of failing one by one.
            await self.store.clear_local_session()
            return await call_next(context)
        token = AccessToken(
            token=f"local:{grant.grant_id}",
            client_id=LOCAL_CLIENT_ID,
            scopes=[SCOPE],
            subject=grant.subject,
            claims=claims_for(grant, perms),
        )
        reset = auth_context_var.set(AuthenticatedUser(token))
        try:
            return await call_next(context)
        finally:
            auth_context_var.reset(reset)

    async def on_list_tools(self, context: MiddlewareContext, call_next):
        tools = await call_next(context)
        user = auth_context_var.get()
        if user is None:
            # Not signed in: list everything so the model knows what exists;
            # calling a tool explains how to log in.
            return tools
        return [t for t in tools if allowed(t, user.access_token)]

    async def on_list_prompts(self, context: MiddlewareContext, call_next):
        prompts = await call_next(context)
        user = auth_context_var.get()
        if user is None:
            return prompts
        return [p for p in prompts if allowed(p, user.access_token)]

    async def on_call_tool(self, context: MiddlewareContext, call_next):
        name = context.message.name
        user = auth_context_var.get()
        if user is not None and name not in PUBLIC_TOOLS and context.fastmcp_context is not None:
            tool = await context.fastmcp_context.fastmcp.get_tool(name)
            if tool is not None and not allowed(tool, user.access_token):
                role = (user.access_token.claims or {}).get("role", "this")
                raise ToolError(f"`{name}` isn't available to your role ({role}). Ask your manager "
                                "or owner if you need this permission.")
        return await call_next(context)
