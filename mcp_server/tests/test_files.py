"""File tools: exports to the Downloads folder, photo upload by local path, media
download, and the guards (allowlist, size cap, local-only paths, pinned host)."""

from __future__ import annotations

import base64
import csv
import struct
import zlib
from pathlib import Path

import pytest
from fastmcp.exceptions import ToolError

from stockpilot_mcp.tools._files import IMAGES, SPREADSHEETS, backend_media_path, read_upload

from .conftest import data
from .test_local_mode import chat_login, local_client  # noqa: F401  (fixture)


def tiny_png() -> bytes:
    """A valid 2x2 PNG without needing Pillow."""
    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    raw = b"".join(b"\x00" + b"\x0f\x76\x6e" * 2 for _ in range(2))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


# ------------------------------------------------------------- end to end
async def test_exports_and_photo_round_trip(local_client, tmp_path):  # noqa: F811
    async with local_client("manager.sqlite3") as manager, local_client("bcook.sqlite3") as cook:
        await chat_login(manager, "manager")
        await chat_login(cook, "b_cook")

        # manager: a day's orders and roster as CSV files in the Downloads folder
        orders = data(await manager.call_tool("export_orders_csv", {"day": "2025-01-15"}))
        saved = Path(orders["saved_to"])
        assert saved.parent == tmp_path / "downloads" and saved.suffix == ".csv"
        rows = list(csv.DictReader(saved.read_text(encoding="utf-8-sig").splitlines()))
        assert rows == [] or {"order_id", "item", "quantity"} <= set(rows[0])
        roster = data(await manager.call_tool("export_roster_csv"))
        assert Path(roster["saved_to"]).name.startswith("roster-")

        # cook: profile photo from a path on this computer, then download it back
        photo = tmp_path / "me.png"
        photo.write_bytes(tiny_png())
        up = data(await cook.call_tool("upload_profile_photo", {"file_path": str(photo)}))
        assert up["uploaded"]["file_name"] == "me.png" and "/media/" in up["profile_photo"]
        got = data(await cook.call_tool("download_media", {"url": up["profile_photo"]}))
        assert Path(got["saved_to"]).read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"

        # guards, through the real tools
        secret = tmp_path / ".env"
        secret.write_text("SECRET_KEY=nope")
        with pytest.raises(ToolError, match="can't be uploaded"):
            await cook.call_tool("upload_profile_photo", {"file_path": str(secret)})
        with pytest.raises(ToolError, match="isn't hosted by StockPilot"):
            await cook.call_tool("download_media", {"url": "https://attacker.example/media/x.png"})


# -------------------------------------------------------------- unit guards
def test_paths_only_in_local_mode(tmp_path):
    f = tmp_path / "menu.xlsx"
    f.write_bytes(b"PK\x03\x04data")
    assert read_upload(local=True, allowed=SPREADSHEETS, file_path=str(f),
                       content_base64=None, filename=None).name == "menu.xlsx"
    with pytest.raises(ToolError, match="local mode"):
        read_upload(local=False, allowed=SPREADSHEETS, file_path=str(f), content_base64=None, filename=None)


def test_extension_allowlist_is_per_tool():
    png = base64.b64encode(tiny_png()).decode()
    assert read_upload(local=False, allowed=IMAGES, file_path=None, content_base64=png, filename="a.png")
    for name in ("a.png.exe", "id_rsa", "a.svg", "a.html"):
        with pytest.raises(ToolError, match="can't be uploaded"):
            read_upload(local=False, allowed=IMAGES, file_path=None, content_base64=png, filename=name)
    with pytest.raises(ToolError, match="can't be uploaded"):
        read_upload(local=False, allowed=SPREADSHEETS, file_path=None, content_base64=png, filename="a.png")


def test_size_cap_and_bad_input(tmp_path):
    big = tmp_path / "big.png"
    big.write_bytes(b"\0" * (5 * 1024 * 1024 + 1))
    with pytest.raises(ToolError, match="5 MB"):
        read_upload(local=True, allowed=IMAGES, file_path=str(big), content_base64=None, filename=None)
    with pytest.raises(ToolError, match="exactly one"):
        read_upload(local=True, allowed=IMAGES, file_path=None, content_base64=None, filename=None)
    with pytest.raises(ToolError, match="base64"):
        read_upload(local=False, allowed=IMAGES, file_path=None, content_base64="%%%", filename="a.png")


def test_media_urls_are_pinned_to_the_backend():
    be = "http://127.0.0.1:8000"
    assert backend_media_path("/media/a.png", be) == f"{be}/media/a.png"
    assert backend_media_path("http://localhost:8000/media/a.png", be) == f"{be}/media/a.png"
    for bad in ("http://169.254.169.254/media/x", "http://127.0.0.1:9999/media/a.png",
                "https://evil.example/media/a.png"):
        with pytest.raises(ToolError, match="isn't hosted"):
            backend_media_path(bad, be)
    with pytest.raises(ToolError, match="Only StockPilot media"):
        backend_media_path("/api/auth/permissions/", be)
