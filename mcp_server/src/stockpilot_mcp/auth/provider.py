"""OAuth 2.1 authorization server that signs users in with their StockPilot account.

How the whole dance works (this is what Claude/ChatGPT/Cursor do for you):

  1. Client calls POST /mcp without a token
       -> 401 + `WWW-Authenticate: Bearer resource_metadata=".../.well-known/oauth-protected-resource/mcp"`
  2. Client reads that metadata, learns who the authorization server is (us),
     then reads /.well-known/oauth-authorization-server.
  3. Client registers itself:   POST /register            (RFC 7591, DCR)
  4. Client opens the browser:  GET  /authorize?...&code_challenge=...   (PKCE)
       -> FastMCP validates the request and calls `authorize()` below.
       -> We park the request and redirect the browser to our /login page.
  5. Human types mobile number + password on /login (see login_page.py).
       -> We verify them against the API's /api/auth/login/, keep the API token
          (encrypted), and redirect the browser to the client's redirect_uri with ?code=...
  6. Client exchanges the code: POST /token (+ code_verifier for PKCE)
       -> `exchange_authorization_code()` hands out an access + refresh token.
  7. Client calls /mcp with `Authorization: Bearer <access token>`.
       -> `load_access_token()` maps it back to the user, and attaches their LIVE
          permission matrix (dynamic RBAC) so FastMCP can filter the tool list.

FastMCP + the MCP SDK implement steps 1-4 and 6 (routes, PKCE, validation).
We only implement the storage callbacks and the login page.
"""

from __future__ import annotations

import json
import time

from fastmcp.server.auth import OAuthProvider
from fastmcp.server.auth.auth import ClientRegistrationOptions, RevocationOptions
from mcp.server.auth.provider import (
    AccessToken,
    AuthorizationCode,
    AuthorizationParams,
    AuthorizeError,
    RefreshToken,
    TokenError,
    construct_redirect_uri,
)
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken

from ..config import Settings
from .permissions import PermissionCache, claims_for
from .store import OAuthStore, new_secret

SCOPE = "stockpilot"


class StockPilotOAuthProvider(OAuthProvider):
    def __init__(self, settings: Settings, store: OAuthStore, permissions: PermissionCache):
        super().__init__(
            base_url=settings.public_url,
            client_registration_options=ClientRegistrationOptions(
                enabled=True,
                valid_scopes=[SCOPE],
                default_scopes=[SCOPE],
            ),
            revocation_options=RevocationOptions(enabled=True),
        )
        self.settings = settings
        self.store = store
        self.permissions = permissions

    # ------------------------------------------------------------ clients
    async def get_client(self, client_id: str) -> OAuthClientInformationFull | None:
        raw = await self.store.get_client(client_id)
        return OAuthClientInformationFull.model_validate_json(raw) if raw else None

    async def register_client(self, client_info: OAuthClientInformationFull) -> None:
        if client_info.client_id is None:
            raise ValueError("client_id is required")
        if client_info.scope:
            unknown = set(client_info.scope.split()) - {SCOPE}
            if unknown:
                raise ValueError(f"Unknown scopes requested: {', '.join(sorted(unknown))}")
        await self.store.save_client(client_info.client_id, client_info.model_dump_json())

    # --------------------------------------------------------- step 4: authorize
    async def authorize(
        self, client: OAuthClientInformationFull, params: AuthorizationParams
    ) -> str:
        """Don't issue a code yet: send the browser to our login page first."""
        if client.client_id is None:
            raise AuthorizeError(error="invalid_request", error_description="Missing client_id")
        request_id = await self.store.create_login_request(
            client.client_id,
            params.model_dump(mode="json"),
            ttl=self.settings.login_session_ttl,
        )
        return f"{self.settings.public_url.rstrip('/')}/login?request={request_id}"

    # ---------------------------------------- step 5: called by the login page
    async def complete_login(
        self,
        request_id: str,
        user_type: str,
        user_id: str,
        user_name: str,
        backend_jwt: str,
        active_branch: int | None = None,
    ) -> str:
        """Create the grant + one-time code; return the client's callback URL."""
        pending = await self.store.get_login_request(request_id)
        if pending is None:
            raise AuthorizeError(
                error="access_denied", error_description="Login request expired, start again."
            )
        client_id, raw_params = pending
        params = AuthorizationParams.model_validate(raw_params)

        grant = await self.store.create_grant(
            client_id=client_id,
            user_type=user_type,
            user_id=user_id,
            user_name=user_name,
            backend_jwt=backend_jwt,
            active_branch=active_branch,
        )
        code = new_secret("spk_code")
        expires_at = time.time() + self.settings.auth_code_ttl
        auth_code = AuthorizationCode(
            code=code,
            client_id=client_id,
            redirect_uri=params.redirect_uri,
            redirect_uri_provided_explicitly=params.redirect_uri_provided_explicitly,
            scopes=params.scopes or [SCOPE],
            expires_at=expires_at,
            code_challenge=params.code_challenge,
            resource=params.resource,
            subject=grant.subject,
        )
        await self.store.save_auth_code(
            code, grant.grant_id, client_id, auth_code.model_dump_json(), expires_at
        )
        await self.store.delete_login_request(request_id)
        return construct_redirect_uri(str(params.redirect_uri), code=code, state=params.state)

    async def login_request_client(self, request_id: str) -> OAuthClientInformationFull | None:
        pending = await self.store.get_login_request(request_id)
        if pending is None:
            return None
        return await self.get_client(pending[0])

    # ---------------------------------------------------- step 6: token exchange
    async def load_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: str
    ) -> AuthorizationCode | None:
        row = await self.store.get_auth_code(authorization_code)
        if row is None:
            return None
        _grant_id, client_id, code_json, expires_at = row
        if client_id != client.client_id or expires_at < time.time():
            return None
        return AuthorizationCode.model_validate_json(code_json)

    async def exchange_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: AuthorizationCode
    ) -> OAuthToken:
        row = await self.store.get_auth_code(authorization_code.code)
        if row is None or not await self.store.consume_auth_code(authorization_code.code):
            raise TokenError("invalid_grant", "Authorization code already used or unknown")
        grant_id = row[0]
        return await self._issue_tokens(
            grant_id, client.client_id or "", authorization_code.scopes, authorization_code.resource
        )

    async def load_refresh_token(
        self, client: OAuthClientInformationFull, refresh_token: str
    ) -> RefreshToken | None:
        rec = await self.store.get_token(refresh_token, "refresh")
        if rec is None or rec.client_id != client.client_id:
            return None
        return RefreshToken(
            token=refresh_token,
            client_id=rec.client_id,
            scopes=rec.scopes,
            expires_at=int(rec.expires_at) if rec.expires_at else None,
            resource=rec.resource,
            subject=rec.grant.subject,
        )

    async def exchange_refresh_token(
        self,
        client: OAuthClientInformationFull,
        refresh_token: RefreshToken,
        scopes: list[str],
    ) -> OAuthToken:
        rec = await self.store.get_token(refresh_token.token, "refresh")
        if rec is None:
            raise TokenError("invalid_grant", "Refresh token unknown or expired")
        requested = scopes or rec.scopes
        if not set(requested).issubset(rec.scopes):
            raise TokenError("invalid_scope", "Cannot widen scopes on refresh")
        # Rotation: the old refresh token (and its access token) stop working.
        await self.store.delete_tokens_of_grant(rec.grant.grant_id)
        return await self._issue_tokens(
            rec.grant.grant_id, rec.client_id, requested, rec.resource
        )

    async def _issue_tokens(
        self, grant_id: str, client_id: str, scopes: list[str], resource: str | None
    ) -> OAuthToken:
        now = time.time()
        access = new_secret("spk_at")
        refresh = new_secret("spk_rt")
        await self.store.save_token(
            access, "access", grant_id, client_id, scopes, resource,
            now + self.settings.access_token_ttl,
        )
        await self.store.save_token(
            refresh, "refresh", grant_id, client_id, scopes, resource,
            now + self.settings.refresh_token_ttl,
        )
        return OAuthToken(
            access_token=access,
            token_type="Bearer",
            expires_in=self.settings.access_token_ttl,
            refresh_token=refresh,
            scope=" ".join(scopes),
        )

    # ------------------------------------------------ step 7: every MCP request
    async def load_access_token(self, token: str) -> AccessToken | None:  # type: ignore[override]
        rec = await self.store.get_token(token, "access")
        if rec is None:
            return None
        permissions = await self.permissions.get(rec.grant.grant_id)
        if permissions is None:
            # The StockPilot session behind this grant is gone (expired, or the user
            # changed their password). Revoke the grant so the client gets a 401 and
            # runs the sign-in flow again, instead of every tool failing.
            await self.store.revoke_grant(rec.grant.grant_id)
            return None
        return AccessToken(
            token=token,
            client_id=rec.client_id,
            scopes=rec.scopes,
            expires_at=int(rec.expires_at) if rec.expires_at else None,
            resource=rec.resource,
            subject=rec.grant.subject,
            claims=claims_for(rec.grant, permissions),
        )

    async def verify_token(self, token: str) -> AccessToken | None:  # type: ignore[override]
        return await self.load_access_token(token)

    async def revoke_token(self, token: AccessToken | RefreshToken) -> None:
        kind = "access" if isinstance(token, AccessToken) else "refresh"
        rec = await self.store.get_token(token.token, kind)
        if rec is not None:
            await self.store.revoke_grant(rec.grant.grant_id)
            self.permissions.forget(rec.grant.grant_id)


def dumps(obj) -> str:  # small helper used by tests/debugging
    return json.dumps(obj, default=str, indent=2)
