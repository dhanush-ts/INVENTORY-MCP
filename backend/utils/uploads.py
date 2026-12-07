"""Validation for user-uploaded files.

Uploads are saved under MEDIA_ROOT and served back to browsers, so a file must be
what it claims to be: an allowed extension, a size cap, and for images the bytes
must actually decode as an image (an .html or .svg renamed to .png is rejected,
which closes stored-XSS through the media folder).
"""

from __future__ import annotations

import os

from django.conf import settings
from PIL import Image, UnidentifiedImageError
from rest_framework import exceptions

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
SPREADSHEET_EXTENSIONS = {".xlsx", ".xls"}


def _check_common(upload, allowed: set[str]) -> str:
    if upload is None:
        raise exceptions.ValidationError("No file uploaded")
    ext = os.path.splitext(upload.name or "")[1].lower()
    if ext not in allowed:
        raise exceptions.ValidationError(
            f"'{ext or upload.name}' files are not allowed. Allowed: {', '.join(sorted(allowed))}")
    limit = settings.MAX_UPLOAD_MB * 1024 * 1024
    if upload.size > limit:
        raise exceptions.ValidationError(f"File is larger than {settings.MAX_UPLOAD_MB} MB")
    if upload.size == 0:
        raise exceptions.ValidationError("File is empty")
    return ext


def validate_image(upload):
    _check_common(upload, IMAGE_EXTENSIONS)
    try:
        upload.seek(0)
        with Image.open(upload) as img:
            img.verify()
            if img.format not in IMAGE_FORMATS:
                raise exceptions.ValidationError("Only JPEG, PNG or WebP images are allowed")
    except (UnidentifiedImageError, OSError, SyntaxError):
        raise exceptions.ValidationError("The file is not a valid image")
    finally:
        upload.seek(0)
    return upload


def validate_spreadsheet(upload):
    ext = _check_common(upload, SPREADSHEET_EXTENSIONS)
    upload.seek(0)
    head = upload.read(8)
    upload.seek(0)
    # .xlsx is a zip container; legacy .xls is an OLE2 compound file
    if ext == ".xlsx" and not head.startswith(b"PK\x03\x04"):
        raise exceptions.ValidationError("The file is not a valid .xlsx workbook")
    if ext == ".xls" and not head.startswith(b"\xd0\xcf\x11\xe0"):
        raise exceptions.ValidationError("The file is not a valid .xls workbook")
    return upload
