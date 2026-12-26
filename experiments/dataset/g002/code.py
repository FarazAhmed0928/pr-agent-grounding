"""Application settings loader with recursive default value merging."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

DEFAULT_SETTINGS: dict[str, Any] = {
    "app_name": "MyApp",
    "debug": False,
    "server": {
        "host": "127.0.0.1",
        "port": 8000,
    },
    "logging": {
        "level": "INFO",
        "file": None,
    },
}


def _deep_merge(base: dict[str, Any], overrides: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge `overrides` into a copy of `base`."""
    result = copy.deepcopy(base)
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def save_settings(path: str | Path, settings: dict[str, Any]) -> None:
    """Write settings to a JSON file, creating parent directories if needed."""
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with file_path.open("w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)
        f.write("\n")


def load_settings(
    path: str | Path,
    defaults: dict[str, Any] | None = None,
    *,
    create_if_missing: bool = False,
) -> dict[str, Any]:
    """Load settings from a JSON file and fill in missing keys from defaults.

    Args:
        path: Path to the JSON settings file.
        defaults: Default settings dictionary. Uses `DEFAULT_SETTINGS` if None.
        create_if_missing: If True and the file does not exist, write the
            default settings to `path`.

    Returns:
        A dictionary containing the merged settings.

    Raises:
        ValueError: If the file contains invalid JSON or a non-object root.
    """
    base_defaults = DEFAULT_SETTINGS if defaults is None else defaults
    file_path = Path(path)

    if not file_path.exists():
        merged = copy.deepcopy(base_defaults)
        if create_if_missing:
            save_settings(file_path, merged)
        return merged

    try:
        with file_path.open("r", encoding="utf-8") as f:
            loaded = json.load(f)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in settings file '{file_path}': {exc}") from exc

    if not isinstance(loaded, dict):
        raise ValueError(
            f"Settings file '{file_path}' must contain a JSON object at the root."
        )

    return _deep_merge(base_defaults, loaded)
