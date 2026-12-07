"""Persistent storage for the OAuth authorization server.

Data model
----------
clients         Apps (Claude, ChatGPT, Cursor, ...) that registered themselves via
                Dynamic Client Registration (RFC 7591).
login_requests  An /authorize call that is waiting for the human to type their
                StockPilot credentials into the login page.
grants          One successful login = one grant. It remembers *who* logged in
                (role, account id, name), the branch an owner is working on, and
                holds the StockPilot API token, encrypted at rest.
auth_codes      Short-lived one-time codes handed back to the client's callback.
tokens          Access + refresh tokens. They point at a grant.

Revoking a grant deletes every code/token that belongs to it, which gives us
"sign out everywhere for this app" for free.

Security notes
--------------
* Codes and tokens are never stored in plain text, only their SHA-256 hash.
  A leaked database file does not leak usable tokens.
* The API token *must* be recoverable (we forward it to the backend), so it is
  encrypted with Fernet (AES-128-CBC + HMAC) using STOCKPILOT_MCP_SECRET_KEY.
* No password is ever stored: it goes from the browser to the API once.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import secrets
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

SCHEMA = """
CREATE TABLE IF NOT EXISTS clients (
    client_id   TEXT PRIMARY KEY,
    info_json   TEXT NOT NULL,
    created_at  REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS login_requests (
    request_id  TEXT PRIMARY KEY,
    client_id   TEXT NOT NULL,
    params_json TEXT NOT NULL,
    expires_at  REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS grants (
    grant_id    TEXT PRIMARY KEY,
    client_id   TEXT NOT NULL,
    user_type   TEXT NOT NULL,
    user_id     TEXT NOT NULL,
    user_name   TEXT NOT NULL,
    backend_jwt BLOB NOT NULL,
    created_at  REAL NOT NULL,
    active_branch INTEGER
);
CREATE TABLE IF NOT EXISTS auth_codes (
    code_hash   TEXT PRIMARY KEY,
    grant_id    TEXT NOT NULL REFERENCES grants(grant_id) ON DELETE CASCADE,
    client_id   TEXT NOT NULL,
    code_json   TEXT NOT NULL,
    expires_at  REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS tokens (
    token_hash  TEXT PRIMARY KEY,
    kind        TEXT NOT NULL CHECK (kind IN ('access', 'refresh')),
    grant_id    TEXT NOT NULL REFERENCES grants(grant_id) ON DELETE CASCADE,
    client_id   TEXT NOT NULL,
    scopes      TEXT NOT NULL,
    resource    TEXT,
    expires_at  REAL
);
CREATE INDEX IF NOT EXISTS idx_tokens_grant ON tokens(grant_id);
-- Local (stdio) mode: who is signed in on this computer. Always one row, id = 1.
CREATE TABLE IF NOT EXISTS local_session (
    id          INTEGER PRIMARY KEY CHECK (id = 1),
    grant_id    TEXT NOT NULL REFERENCES grants(grant_id) ON DELETE CASCADE
);
"""


def hash_secret(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def new_secret(prefix: str) -> str:
    """Random, URL-safe secret with a recognisable prefix (helps secret scanners)."""
    return f"{prefix}_{secrets.token_urlsafe(32)}"


@dataclass(frozen=True)
class Grant:
    grant_id: str
    client_id: str
    user_type: str
    user_id: str
    user_name: str
    active_branch: int | None = None

    @property
    def subject(self) -> str:
        return f"{self.user_type}:{self.user_id}"


@dataclass(frozen=True)
class TokenRecord:
    kind: str
    grant: Grant
    client_id: str
    scopes: list[str]
    resource: str | None
    expires_at: float | None


class OAuthStore:
    """Small SQLite-backed store. All public methods are async (run in a thread)."""

    def __init__(self, db_path: Path, secret_key: str):
        self._db_path = Path(db_path)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._fernet = Fernet(self._resolve_key(secret_key))
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.execute("PRAGMA journal_mode = WAL")
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    # ------------------------------------------------------------------ infra
    def _resolve_key(self, secret_key: str) -> bytes:
        if secret_key:
            return secret_key.encode()
        key_file = self._db_path.with_suffix(".key")
        if key_file.exists():
            return key_file.read_bytes().strip()
        key = Fernet.generate_key()
        key_file.write_bytes(key)
        return key

    def _run(self, fn, *args):
        def locked():
            with self._lock:
                try:
                    result = fn(*args)
                    self._conn.commit()
                    return result
                except Exception:
                    self._conn.rollback()
                    raise

        return asyncio.to_thread(locked)

    def close(self) -> None:
        self._conn.close()

    def _encrypt(self, value: str) -> bytes:
        return self._fernet.encrypt(value.encode())

    def _decrypt(self, value: bytes) -> str | None:
        try:
            return self._fernet.decrypt(value).decode()
        except InvalidToken:
            return None

    # ---------------------------------------------------------------- clients
    async def save_client(self, client_id: str, info_json: str) -> None:
        await self._run(
            lambda: self._conn.execute(
                "INSERT OR REPLACE INTO clients VALUES (?, ?, ?)",
                (client_id, info_json, time.time()),
            )
        )

    async def get_client(self, client_id: str) -> str | None:
        def q():
            row = self._conn.execute(
                "SELECT info_json FROM clients WHERE client_id = ?", (client_id,)
            ).fetchone()
            return row["info_json"] if row else None

        return await self._run(q)

    # --------------------------------------------------------- login requests
    async def create_login_request(
        self, client_id: str, params: dict[str, Any], ttl: int
    ) -> str:
        request_id = secrets.token_urlsafe(24)
        await self._run(
            lambda: self._conn.execute(
                "INSERT INTO login_requests VALUES (?, ?, ?, ?)",
                (request_id, client_id, json.dumps(params), time.time() + ttl),
            )
        )
        return request_id

    async def get_login_request(self, request_id: str) -> tuple[str, dict] | None:
        def q():
            row = self._conn.execute(
                "SELECT client_id, params_json, expires_at FROM login_requests WHERE request_id = ?",
                (request_id,),
            ).fetchone()
            if not row:
                return None
            if row["expires_at"] < time.time():
                self._conn.execute(
                    "DELETE FROM login_requests WHERE request_id = ?", (request_id,)
                )
                return None
            return row["client_id"], json.loads(row["params_json"])

        return await self._run(q)

    async def delete_login_request(self, request_id: str) -> None:
        await self._run(
            lambda: self._conn.execute(
                "DELETE FROM login_requests WHERE request_id = ?", (request_id,)
            )
        )

    # ----------------------------------------------------------------- grants
    async def create_grant(
        self,
        client_id: str,
        user_type: str,
        user_id: str,
        user_name: str,
        backend_jwt: str,
        active_branch: int | None = None,
    ) -> Grant:
        grant = Grant(
            grant_id=secrets.token_urlsafe(16),
            client_id=client_id,
            user_type=user_type,
            user_id=user_id,
            user_name=user_name,
            active_branch=active_branch,
        )
        await self._run(
            lambda: self._conn.execute(
                "INSERT INTO grants VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    grant.grant_id,
                    client_id,
                    user_type,
                    user_id,
                    user_name,
                    self._encrypt(backend_jwt),
                    time.time(),
                    active_branch,
                ),
            )
        )
        return grant

    async def get_backend_jwt(self, grant_id: str) -> str | None:
        def q():
            row = self._conn.execute(
                "SELECT backend_jwt FROM grants WHERE grant_id = ?", (grant_id,)
            ).fetchone()
            return row["backend_jwt"] if row else None

        blob = await self._run(q)
        return self._decrypt(blob) if blob else None

    async def get_grant(self, grant_id: str) -> Grant | None:
        def q():
            row = self._conn.execute(
                "SELECT grant_id, client_id, user_type, user_id, user_name, active_branch FROM grants WHERE grant_id = ?",
                (grant_id,),
            ).fetchone()
            return Grant(**dict(row)) if row else None

        return await self._run(q)

    # ------------------------------------------------- local (stdio) session
    async def get_local_grant(self) -> Grant | None:
        """The grant signed in on this computer (local mode), if any."""

        def q():
            row = self._conn.execute(
                """SELECT g.grant_id, g.client_id, g.user_type, g.user_id, g.user_name, g.active_branch
                   FROM local_session s JOIN grants g ON g.grant_id = s.grant_id WHERE s.id = 1"""
            ).fetchone()
            return Grant(**dict(row)) if row else None

        return await self._run(q)

    async def set_local_grant(self, grant_id: str) -> None:
        """Make `grant_id` the local session, revoking the previous local login."""

        def q():
            old = self._conn.execute("SELECT grant_id FROM local_session WHERE id = 1").fetchone()
            if old and old["grant_id"] != grant_id:
                self._conn.execute("DELETE FROM grants WHERE grant_id = ?", (old["grant_id"],))
            self._conn.execute(
                "INSERT OR REPLACE INTO local_session (id, grant_id) VALUES (1, ?)", (grant_id,)
            )

        await self._run(q)

    async def set_active_branch(self, grant_id: str, branch_id: int) -> None:
        await self._run(
            lambda: self._conn.execute(
                "UPDATE grants SET active_branch = ? WHERE grant_id = ?", (branch_id, grant_id)
            )
        )

    async def clear_local_session(self) -> None:
        def q():
            row = self._conn.execute("SELECT grant_id FROM local_session WHERE id = 1").fetchone()
            if row:
                self._conn.execute("DELETE FROM grants WHERE grant_id = ?", (row["grant_id"],))

        await self._run(q)

    async def revoke_grant(self, grant_id: str) -> None:
        # ON DELETE CASCADE removes codes and tokens of this grant.
        await self._run(
            lambda: self._conn.execute("DELETE FROM grants WHERE grant_id = ?", (grant_id,))
        )

    # ------------------------------------------------------------- auth codes
    async def save_auth_code(
        self, code: str, grant_id: str, client_id: str, code_json: str, expires_at: float
    ) -> None:
        await self._run(
            lambda: self._conn.execute(
                "INSERT INTO auth_codes VALUES (?, ?, ?, ?, ?)",
                (hash_secret(code), grant_id, client_id, code_json, expires_at),
            )
        )

    async def get_auth_code(self, code: str) -> tuple[str, str, str, float] | None:
        """Returns (grant_id, client_id, code_json, expires_at)."""

        def q():
            row = self._conn.execute(
                "SELECT grant_id, client_id, code_json, expires_at FROM auth_codes WHERE code_hash = ?",
                (hash_secret(code),),
            ).fetchone()
            return tuple(row) if row else None

        return await self._run(q)

    async def consume_auth_code(self, code: str) -> bool:
        """Delete the code. Returns False if it was already used (replay)."""

        def q():
            cur = self._conn.execute(
                "DELETE FROM auth_codes WHERE code_hash = ?", (hash_secret(code),)
            )
            return cur.rowcount == 1

        return await self._run(q)

    # ----------------------------------------------------------------- tokens
    async def save_token(
        self,
        token: str,
        kind: str,
        grant_id: str,
        client_id: str,
        scopes: list[str],
        resource: str | None,
        expires_at: float | None,
    ) -> None:
        await self._run(
            lambda: self._conn.execute(
                "INSERT INTO tokens VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    hash_secret(token),
                    kind,
                    grant_id,
                    client_id,
                    " ".join(scopes),
                    resource,
                    expires_at,
                ),
            )
        )

    async def get_token(self, token: str, kind: str) -> TokenRecord | None:
        def q():
            row = self._conn.execute(
                """
                SELECT t.kind, t.client_id, t.scopes, t.resource, t.expires_at,
                       g.grant_id, g.client_id AS g_client, g.user_type, g.user_id, g.user_name,
                       g.active_branch
                FROM tokens t JOIN grants g ON g.grant_id = t.grant_id
                WHERE t.token_hash = ? AND t.kind = ?
                """,
                (hash_secret(token), kind),
            ).fetchone()
            if not row:
                return None
            if row["expires_at"] is not None and row["expires_at"] < time.time():
                self._conn.execute(
                    "DELETE FROM tokens WHERE token_hash = ?", (hash_secret(token),)
                )
                return None
            return TokenRecord(
                kind=row["kind"],
                client_id=row["client_id"],
                scopes=row["scopes"].split() if row["scopes"] else [],
                resource=row["resource"],
                expires_at=row["expires_at"],
                grant=Grant(
                    grant_id=row["grant_id"],
                    client_id=row["g_client"],
                    user_type=row["user_type"],
                    user_id=row["user_id"],
                    user_name=row["user_name"],
                    active_branch=row["active_branch"],
                ),
            )

        return await self._run(q)

    async def delete_tokens_of_grant(self, grant_id: str) -> None:
        await self._run(
            lambda: self._conn.execute("DELETE FROM tokens WHERE grant_id = ?", (grant_id,))
        )

    async def purge_expired(self) -> None:
        now = time.time()

        def q():
            self._conn.execute("DELETE FROM login_requests WHERE expires_at < ?", (now,))
            self._conn.execute("DELETE FROM auth_codes WHERE expires_at < ?", (now,))
            self._conn.execute(
                "DELETE FROM tokens WHERE expires_at IS NOT NULL AND expires_at < ?", (now,)
            )

        await self._run(q)
