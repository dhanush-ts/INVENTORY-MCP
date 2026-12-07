"""Thin async client for the StockPilot Django REST API.

The MCP server never touches the database. Every tool call becomes the same HTTP
request the React app would make, carrying the signed-in user's own API token.
That means:

* Django stays the single source of truth for data, tenant isolation and RBAC.
* The MCP server can be deployed anywhere that can reach the API.
* If a role can't do something in the web app, its AI assistant can't either.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from typing import Any

import httpx
from fastmcp.exceptions import ToolError


class BackendAuthError(ToolError):
    """The API rejected the stored token (expired, or revoked by a password change)."""


class LoginRateLimited(Exception):
    """The API's brute-force throttle kicked in (HTTP 429)."""


@dataclass(frozen=True)
class LoginResult:
    token: str
    role: str        # owner | manager | supervisor | cashier | cook
    user_id: str     # numeric account id (never the phone number, which is personal data)


def _token_user_id(token: str) -> str:
    """Read the account id from the JWT payload. No verification needed: we just got
    the token from the API itself, and the API verifies it on every request."""
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        return str(json.loads(base64.urlsafe_b64decode(payload))["id"])
    except Exception:
        return "unknown"


class BackendClient:
    def __init__(self, base_url: str, timeout: float = 60.0):
        self.base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            base_url=self.base_url + "/api/",
            timeout=timeout,
            headers={"Accept": "application/json"},
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    # ------------------------------------------------------------------ auth
    async def login(self, mobile_no: str, password: str) -> LoginResult | None:
        """Exchange StockPilot credentials for an API token. None if rejected."""
        resp = await self._client.post("auth/login/", json={"mobile_no": mobile_no, "password": password})
        if resp.status_code == 200:
            body = resp.json()
            return LoginResult(token=body["token"], role=body["user_type"], user_id=_token_user_id(body["token"]))
        if resp.status_code in (400, 401, 404):
            return None
        if resp.status_code == 429:
            raise LoginRateLimited()
        resp.raise_for_status()
        return None

    async def display_name(self, token: str, fallback: str) -> str:
        try:
            profile = await self.request("GET", "user/profile/", token)
            name = f"{profile.get('first_name', '')} {profile.get('last_name', '')}".strip()
            return name or fallback
        except ToolError:
            return fallback

    # --------------------------------------------------------------- generic
    async def request(
        self,
        method: str,
        path: str,
        token: str | None,
        *,
        params: dict | None = None,
        json: Any = None,
        data: Any = None,
        files: Any = None,
    ) -> Any:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        try:
            resp = await self._client.request(
                method, path, headers=headers, params=params, json=json, data=data, files=files
            )
        except httpx.HTTPError as exc:
            raise ToolError(
                f"StockPilot is unreachable ({type(exc).__name__}). Try again in a moment."
            ) from exc

        # 401 = "who are you?" (expired/revoked sign-in) -> sign in again.
        # 403 = the user's ROLE lacks this permission (dynamic RBAC).
        # 404 = doesn't exist, or belongs to another restaurant (tenant isolation).
        if resp.status_code == 401:
            raise BackendAuthError(
                "Your StockPilot session is no longer valid (it expired or the password was "
                "changed). Sign in again."
            )
        if resp.status_code == 403:
            raise ToolError(f"Not allowed for your role: {_detail(resp)}")
        if resp.status_code == 404:
            raise ToolError(f"Not found: {_detail(resp)}")
        if resp.status_code == 503:
            raise ToolError(f"Temporarily unavailable: {_detail(resp)}")
        if resp.status_code >= 400:
            raise ToolError(f"StockPilot rejected the request ({resp.status_code}): {_detail(resp)}")

        if not resp.content:
            return {"detail": "Success"}
        if "application/json" in resp.headers.get("content-type", ""):
            return resp.json()
        return {"content_type": resp.headers.get("content-type", ""), "size_bytes": len(resp.content)}

    async def get_bytes(self, url: str, token: str) -> tuple[bytes, str]:
        resp = await self._client.get(url, headers={"Authorization": f"Bearer {token}"})
        if resp.status_code >= 400:
            raise ToolError(f"Download failed ({resp.status_code}).")
        return resp.content, resp.headers.get("content-type", "application/octet-stream")


def _detail(resp: httpx.Response) -> str:
    try:
        body = resp.json()
    except ValueError:
        text = resp.text.strip()
        return text[:300] if text and "<html" not in text.lower() else resp.reason_phrase
    if isinstance(body, dict):
        for key in ("detail", "error", "non_field_errors"):
            if key in body:
                return str(body[key])
    if isinstance(body, list) and body:
        return "; ".join(map(str, body))[:500]
    return str(body)[:500]
