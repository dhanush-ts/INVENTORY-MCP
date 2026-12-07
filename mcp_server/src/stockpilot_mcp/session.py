"""Per-request helpers: "who is calling?", "call StockPilot as them", and the
permission checks that decide which tools each user's AI can see."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fastmcp.exceptions import ToolError
from fastmcp.server.auth import AccessToken
from fastmcp.server.dependencies import get_access_token
from fastmcp.utilities.authorization import AuthContext

from .auth.permissions import PermissionCache
from .auth.store import OAuthStore
from .backend import BackendClient


@dataclass
class Services:
    """Long-lived objects shared by all tools (created once in server.py)."""

    store: OAuthStore
    backend: BackendClient
    permissions: PermissionCache
    backend_url: str = "http://localhost:8000"
    # local (stdio) mode: uploads may read files from this computer, downloads are saved here
    local: bool = False
    download_dir: Path = field(default_factory=lambda: Path.home() / "Downloads" / "StockPilot")


@dataclass(frozen=True)
class CurrentUser:
    role: str
    user_id: str
    name: str
    grant_id: str
    permissions: dict

    @property
    def is_owner(self) -> bool:
        return self.role == "owner"

    def can(self, feature: str, action: str) -> bool:
        return action in self.permissions.get(feature, ())


NOT_SIGNED_IN = ("Not signed in to StockPilot. Call the `login` tool (local mode) or reconnect "
                 "this MCP server to sign in.")


def current_user() -> CurrentUser:
    token: AccessToken | None = get_access_token()
    claims = (token.claims if token else None) or {}
    if not claims.get("grant_id"):
        raise ToolError(NOT_SIGNED_IN)
    return CurrentUser(
        role=claims["role"],
        user_id=claims["user_id"],
        name=claims.get("name", claims["user_id"]),
        grant_id=claims["grant_id"],
        permissions=claims.get("permissions") or {},
    )


class Api:
    """Calls the StockPilot API on behalf of the current user.

    Owners run several branches. Their requests carry ?branch=<active branch>
    (chosen with `use_branch`, or per call with branch_id). The API validates that
    the branch belongs to their restaurant. Employees are pinned to their own
    branch by the API, so no parameter is sent.
    """

    def __init__(self, services: Services):
        self._svc = services

    async def _jwt(self) -> str:
        jwt = await self._svc.store.get_backend_jwt(current_user().grant_id)
        if not jwt:
            raise ToolError("Session not found. " + NOT_SIGNED_IN)
        return jwt

    async def branch_params(self, branch_id: int | None = None) -> dict:
        user = current_user()
        if not user.is_owner:
            return {}
        if branch_id is None:
            grant = await self._svc.store.get_grant(user.grant_id)
            branch_id = grant.active_branch if grant else None
        if branch_id is None:
            raise ToolError("You manage several branches: call list_branches, then use_branch "
                            "(or pass branch_id).")
        return {"branch": branch_id}

    async def call(self, method: str, path: str, *, branch_id: int | None = None, params: dict | None = None,
                   json: Any = None, data: Any = None, files: Any = None) -> Any:
        query = {**(await self.branch_params(branch_id)), **(params or {})}
        return await self._svc.backend.request(method, path, await self._jwt(), params=query or None,
                                               json=json, data=data, files=files)

    async def get(self, path: str, **kw) -> Any:
        return await self.call("GET", path, **kw)

    async def post(self, path: str, json: Any = None, **kw) -> Any:
        return await self.call("POST", path, json=json, **kw)

    async def patch(self, path: str, json: Any = None, **kw) -> Any:
        return await self.call("PATCH", path, json=json, **kw)

    async def delete(self, path: str, **kw) -> Any:
        return await self.call("DELETE", path, **kw)

    async def get_bytes(self, url: str) -> tuple[bytes, str]:
        return await self._svc.backend.get_bytes(url, await self._jwt())


# ------------------------------------------------------- permission checks
# FastMCP evaluates these against the caller's token for tools/list AND tools/call.
# Tools that fail are hidden, so a cook's assistant never even sees `set_pay_rate`.
def _claims(ctx: AuthContext) -> dict:
    return (ctx.token.claims or {}) if ctx.token is not None else {}


def can(feature: str, action: str):
    """Visible only if the user's live permission matrix grants (feature, action)."""

    def check(ctx: AuthContext) -> bool:
        return action in (_claims(ctx).get("permissions") or {}).get(feature, ())

    check.__name__ = f"can({feature}.{action})"
    check.requirement = (feature, action)  # type: ignore[attr-defined]
    return check


def _signed_in(ctx: AuthContext) -> bool:
    return bool(_claims(ctx).get("grant_id"))


def _owner(ctx: AuthContext) -> bool:
    return _claims(ctx).get("role") == "owner"


def _employee(ctx: AuthContext) -> bool:
    return _signed_in(ctx) and _claims(ctx).get("role") != "owner"


SIGNED_IN = _signed_in
OWNER = _owner          # e.g. switching between branches
EMPLOYEE = _employee    # "my shifts", "my earnings": people who work shifts
