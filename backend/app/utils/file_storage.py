import os
import uuid
from pathlib import Path
from datetime import datetime
from fastapi import UploadFile, HTTPException, status
from app.core.config import ROOT_DIR, settings


def sanitize_filename(filename: str) -> str:
    """Sanitize user-provided filename by removing path traversal characters."""
    return Path(filename).name


def validate_file(file: UploadFile, content: bytes) -> str:
    """
    Validate file extension, mime-type sanity, and maximum file size.
    Returns normalized file extension.
    """
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must have a filename"
        )

    # Check extension
    clean_name = sanitize_filename(file.filename)
    parts = clean_name.rsplit(".", 1)
    if len(parts) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file has no extension"
        )

    ext = parts[1].lower()
    if ext not in settings.ALLOWED_FILE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File extension '.{ext}' is not supported. Allowed: {sorted(settings.ALLOWED_FILE_TYPES)}"
        )

    # Check file size
    max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.MAX_FILE_SIZE_MB}MB"
        )

    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty"
        )

    signatures = {
        "pdf": (b"%PDF-",),
        "png": (b"\x89PNG\r\n\x1a\n",),
        "jpg": (b"\xff\xd8\xff",),
        "jpeg": (b"\xff\xd8\xff",),
        "tiff": (b"II*\x00", b"MM\x00*", b"II+\x00", b"MM\x00+"),
    }
    if not any(content.startswith(signature) for signature in signatures[ext]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File content does not match the .{ext} extension",
        )

    return ext


def save_upload_file(file: UploadFile, content: bytes) -> tuple[str, str]:
    """
    Saves uploaded file into storage directory using UUID-based filename.
    Never trusts user-provided filesystem paths.
    Returns (relative_storage_path, original_filename).
    """
    ext = validate_file(file, content)
    original_filename = sanitize_filename(file.filename or "document")

    # Organize by YYYY/MM to avoid millions of files in one directory
    now = datetime.utcnow()
    rel_dir = os.path.join(str(now.year), f"{now.month:02d}")
    abs_dir = Path(settings.UPLOAD_DIR) / rel_dir
    abs_dir.mkdir(parents=True, exist_ok=True)

    # Generate UUID filename
    unique_name = f"{uuid.uuid4().hex}.{ext}"
    abs_path = abs_dir / unique_name

    with open(abs_path, "wb") as f:
        f.write(content)

    try:
        stored_path = abs_path.relative_to(ROOT_DIR).as_posix()
    except ValueError:
        stored_path = str(abs_path)
    return stored_path, original_filename
