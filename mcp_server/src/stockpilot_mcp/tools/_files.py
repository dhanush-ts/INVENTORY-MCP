"""Getting files into and out of StockPilot through an AI chat.

UPLOADS (menu spreadsheets, branch and profile photos): a tool gets its file from
exactly one of two places:
  file_path       a file on the user's computer. LOCAL MODE ONLY: in HTTP mode the
                  server may run on another machine, so a path would read *its* disk.
  content_base64  raw bytes, for clients that can attach binary data.

Guards: a 5 MB cap (the API's own limit) and a per-tool extension allowlist
(images for photos, .xlsx/.xls for the menu import). A prompt-injected assistant
can't "upload" ~/.ssh/id_rsa or a .env file: it isn't on any allowlist.

DOWNLOADS: local mode saves into ~/Downloads/StockPilot and returns the path.
HTTP mode returns the file inline as an MCP embedded resource. Media links are
fetched only from the configured StockPilot backend, because the request carries
the user's token.
"""

from __future__ import annotations

import base64
import binascii
import mimetypes
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated
from urllib.parse import urlparse

from fastmcp.exceptions import ToolError
from fastmcp.utilities.types import File
from pydantic import Field

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
IMAGES = {".png", ".jpg", ".jpeg", ".webp"}
SPREADSHEETS = {".xlsx", ".xls"}

FilePath = Annotated[str | None, Field(
    description="Full path of a file on the user's computer, e.g. C:\\Users\\me\\Documents\\menu.xlsx "
                "(local mode only). Ask the user for the path if unsure.")]
Base64Content = Annotated[str | None, Field(description="File bytes, base64-encoded, used with `filename`.")]
FileName = Annotated[str | None, Field(
    description="File name with extension (required with content_base64), e.g. menu.xlsx")]


@dataclass
class Upload:
    name: str
    data: bytes
    mime: str

    def as_httpx(self, field: str) -> dict:
        return {field: (self.name, self.data, self.mime)}

    def summary(self) -> dict:
        return {"file_name": self.name, "size_bytes": len(self.data)}


def _check_name(name: str, allowed: set[str]) -> str:
    name = Path(name.replace("\\", "/")).name.strip()
    if not name:
        raise ToolError("A file name is required.")
    ext = Path(name).suffix.lower()
    if ext not in allowed:
        raise ToolError(f"'{ext or name}' files can't be uploaded here. Allowed: {', '.join(sorted(allowed))}")
    return name


def _check_size(data: bytes) -> bytes:
    if not data:
        raise ToolError("The file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ToolError(f"The file is {len(data) / (1024 * 1024):.1f} MB; the limit is 5 MB.")
    return data


def read_upload(
    *, local: bool, allowed: set[str], file_path: str | None, content_base64: str | None,
    filename: str | None,
) -> Upload:
    if bool(file_path) == bool(content_base64):
        raise ToolError("Give exactly one of: file_path (a file on this computer) or content_base64 (+ filename).")

    if file_path:
        if not local:
            raise ToolError(
                "file_path only works when StockPilot's MCP server runs on this computer (local mode). "
                "Send the file as content_base64 with a filename instead."
            )
        path = Path(file_path.strip().strip('"')).expanduser()
        if not path.is_file():
            raise ToolError(f"No file found at {path}. Check the path with the user.")
        name = _check_name(filename or path.name, allowed)
        if path.stat().st_size > MAX_UPLOAD_BYTES:
            raise ToolError("The file is larger than the 5 MB limit.")
        data = _check_size(path.read_bytes())
    else:
        name = _check_name(filename or "", allowed)
        try:
            data = base64.b64decode(content_base64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ToolError("content_base64 isn't valid base64.") from exc
        data = _check_size(data)

    mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
    return Upload(name, data, mime)


# ----------------------------------------------------------------- downloads
def backend_media_path(url: str, backend_url: str) -> str:
    """Accept only files served by OUR backend (the request carries the user's JWT),
    and return its absolute URL on the configured backend."""
    file_url, ours = urlparse(url), urlparse(backend_url)
    if file_url.scheme and (file_url.scheme, file_url.netloc) != (ours.scheme, ours.netloc):
        # localhost vs 127.0.0.1 is the same machine; anything else is refused
        same_host = {file_url.hostname, ours.hostname} <= {"localhost", "127.0.0.1"}
        if not (same_host and file_url.port == ours.port):
            raise ToolError("That file isn't hosted by StockPilot, so it won't be downloaded "
                            "(your sign-in is never sent to other sites).")
    path = file_url.path
    if not path.startswith("/media/"):
        raise ToolError("Only StockPilot media files can be downloaded.")
    return backend_url.rstrip("/") + path


def _safe_name(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", Path(name).name).strip(" .")
    return name or "download"


def deliver(data: bytes, name: str, mime: str, *, local: bool, download_dir: Path):
    """Local mode: save to the Downloads folder. HTTP mode: return the file inline."""
    name = _safe_name(name)
    if not local:
        return File(data=data, name=name, format=Path(name).suffix.lstrip(".") or None)
    download_dir.mkdir(parents=True, exist_ok=True)
    target = download_dir / name
    stem, suffix, n = target.stem, target.suffix, 1
    while target.exists():
        target = download_dir / f"{stem} ({n}){suffix}"
        n += 1
    target.write_bytes(data)
    return {"saved_to": str(target), "size_bytes": len(data), "content_type": mime}
