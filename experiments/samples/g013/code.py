from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import BinaryIO


def sanitize_filename(filename: str) -> str:
    """Strip directory paths and unsafe characters from a user-provided filename."""
    # Normalize Windows/POSIX separators and keep only the final component
    name = Path(filename.replace("\\", "/")).name
    # Replace unsafe characters with underscores and trim leading/trailing dots/underscores
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name).strip("._")

    if not name:
        raise ValueError("Invalid or empty filename.")

    return name


def save_user_upload(
    file_obj: BinaryIO,
    user_id: str,
    filename: str,
    base_upload_dir: str | Path = "uploads",
) -> Path:
    """
    Save an uploaded binary file stream into a user's directory using a
    sanitized version of the user-provided filename.
    """
    # Validate user_id so it cannot escape the base directory
    if not re.fullmatch(r"[A-Za-z0-9_-]+", user_id):
        raise ValueError("Invalid user_id.")

    base_dir = Path(base_upload_dir).resolve()
    user_dir = (base_dir / user_id).resolve()

    if not user_dir.is_relative_to(base_dir):
        raise ValueError("Resolved user directory escapes base upload directory.")

    safe_filename = sanitize_filename(filename)
    target_path = (user_dir / safe_filename).resolve()

    if not target_path.is_relative_to(user_dir):
        raise ValueError("Resolved file path escapes user directory.")

    user_dir.mkdir(parents=True, exist_ok=True)

    with target_path.open("wb") as destination:
        shutil.copyfileobj(file_obj, destination)

    return target_path
