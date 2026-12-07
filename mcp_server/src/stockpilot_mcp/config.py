"""Runtime configuration, loaded from environment variables or a .env file.

Every setting has the prefix STOCKPILOT_MCP_, e.g. STOCKPILOT_MCP_BACKEND_URL.
"""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="STOCKPILOT_MCP_",
        env_file=".env",
        extra="ignore",
    )

    # Where the existing Django REST API lives (root that contains /api/...).
    backend_url: str = "http://localhost:8000"

    # Where *this* MCP server is reachable by clients. In production this must be
    # the public HTTPS URL (e.g. https://mcp.your-domain.example), because it
    # is baked into the OAuth discovery documents.
    public_url: str = "http://localhost:9000"
    host: str = "127.0.0.1"
    port: int = 9000

    # Key used to encrypt the Django JWTs we store on disk. Generate one with:
    #   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    # If left empty a key is generated and written next to the database
    # (fine for local dev, set it explicitly in production).
    secret_key: str = ""

    # SQLite file that holds OAuth clients, codes and tokens.
    db_path: Path = Path("stockpilot_mcp.sqlite3")

    access_token_ttl: int = Field(default=60 * 60, description="seconds")
    refresh_token_ttl: int = Field(default=30 * 24 * 60 * 60, description="seconds")
    auth_code_ttl: int = Field(default=5 * 60, description="seconds")
    login_session_ttl: int = Field(default=10 * 60, description="seconds")

    # A user's permission matrix (dynamic RBAC) is cached this long, then re-read
    # from the API, so role changes made in the admin reach the AI within seconds.
    permissions_ttl: int = Field(default=30, description="seconds")

    # The scheduler and sales forecasting (ARIMA) can take a while on big branches.
    backend_timeout: float = 60.0

    # Local (stdio) mode only: how long the `login` tool waits for the browser
    # sign-in before returning the link, and whether it opens the browser itself.
    login_wait_seconds: int = 50
    open_browser: bool = True
    # Local mode: where downloaded files (exports, photos) are saved.
    download_dir: Path = Field(default_factory=lambda: Path.home() / "Downloads" / "StockPilot")


@lru_cache
def get_settings() -> Settings:
    return Settings()
