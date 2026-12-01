"""Application configuration helpers."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from flask import current_app

DEFAULT_DATA_DIR_NAME = "data"
AUTH_FILENAME = "auth.json"
SECRET_KEY_FILENAME = "secret_key"


def project_root() -> Path:
    return Path(__file__).resolve().parent


def default_data_dir() -> Path:
    return project_root().parent / DEFAULT_DATA_DIR_NAME


def _config_path(key: str) -> Path | None:
    try:
        value = current_app.config.get(key)
    except RuntimeError:
        return None
    if value:
        return Path(value)
    return None


def data_dir() -> Path:
    configured = _config_path("DATA_DIR")
    if configured is not None:
        return configured
    return default_data_dir()


def auth_file_path() -> Path:
    configured = _config_path("AUTH_FILE")
    if configured is not None:
        return configured
    return data_dir() / AUTH_FILENAME


def ensure_data_dir() -> Path:
    """Create data/ on first run; restrict directory mode where the OS allows."""
    root = data_dir()
    root.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(root, 0o700)
    except OSError:
        pass
    return root


def resolve_secret_key(*, testing: bool = False) -> str:
    """Load SECRET_KEY from env, or persist a generated key under data/ (never hardcode)."""
    if testing:
        return "test-secret-key-for-pytest-only"

    env_key = os.environ.get("FLASK_SECRET_KEY") or os.environ.get("SECRET_KEY")
    if env_key:
        return env_key

    root = ensure_data_dir()
    key_file = root / SECRET_KEY_FILENAME
    if key_file.is_file():
        return key_file.read_text(encoding="utf-8").strip()

    key = secrets.token_hex(32)
    key_file.write_text(key, encoding="utf-8")
    try:
        key_file.chmod(0o600)
    except OSError:
        pass
    return key