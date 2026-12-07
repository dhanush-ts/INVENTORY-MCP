"""Dynamic RBAC for the AI: the signed-in user's live permission matrix.

StockPilot's roles aren't hard-coded. Each role (manager, supervisor, cashier,
cook) holds rows like ("menu_item", "create") that admins edit in the Django admin,
and owners have their own matrix. `GET /api/auth/permissions/` returns it:

    {"menu_item": {"can_read": true, "can_create": true, "can_update": false, ...}, ...}

The web app draws its sidebar from that matrix. The MCP server draws the AI's TOOL
LIST from the same matrix: every tool declares the (feature, action) it needs, and
a tool is visible only if the matrix grants it. Change a role in the admin and,
within `permissions_ttl` seconds, every AI assistant signed in with that role
gains or loses the matching tools, and the client is notified (tools/list_changed).

This is defence in depth, not the security boundary: Django still checks every
request. Hiding tools keeps the model from planning actions the user can't take.
"""

from __future__ import annotations

import logging
import time

from fastmcp.exceptions import ToolError

from ..backend import BackendAuthError, BackendClient
from .store import Grant, OAuthStore

log = logging.getLogger(__name__)

Permissions = dict[str, list[str]]   # {"menu_item": ["create", "read"], ...}


def compact(matrix: dict) -> Permissions:
    out: Permissions = {}
    for feature, actions in (matrix or {}).items():
        granted = sorted(a.removeprefix("can_") for a, allowed in actions.items() if allowed)
        if granted:
            out[feature] = granted
    return out


class PermissionCache:
    def __init__(self, store: OAuthStore, backend: BackendClient, ttl: int = 30):
        self.store = store
        self.backend = backend
        self.ttl = ttl
        self._cache: dict[str, tuple[float, Permissions]] = {}

    def forget(self, grant_id: str) -> None:
        self._cache.pop(grant_id, None)

    async def get(self, grant_id: str) -> Permissions | None:
        """The grant's permissions, or None if its API session is no longer valid
        (token expired, or revoked because the password was changed)."""
        hit = self._cache.get(grant_id)
        if hit and hit[0] > time.monotonic():
            return hit[1]
        jwt = await self.store.get_backend_jwt(grant_id)
        if not jwt:
            return None
        try:
            perms = compact(await self.backend.request("GET", "auth/permissions/", jwt))
        except BackendAuthError:
            self.forget(grant_id)
            return None
        except ToolError:
            # API unreachable: keep the last known matrix rather than hiding every tool
            log.warning("permissions refresh failed for a grant; using cached value")
            return hit[1] if hit else {}
        self._cache[grant_id] = (time.monotonic() + self.ttl, perms)
        return perms


def claims_for(grant: Grant, permissions: Permissions) -> dict:
    # Everything a tool needs to know about the caller. The API token is NOT here on
    # purpose: tools fetch it from the encrypted store only when they call the API.
    return {
        "sub": grant.subject,
        "role": grant.user_type,
        "user_id": grant.user_id,
        "name": grant.user_name,
        "grant_id": grant.grant_id,
        "permissions": permissions,
    }
