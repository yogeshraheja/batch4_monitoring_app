"""Local admin authentication (demo only — not for production)."""

from __future__ import annotations

import json
import secrets
import time
from functools import wraps
from pathlib import Path
from typing import TYPE_CHECKING, Callable, TypeVar

from flask import flash, jsonify, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from app.config import auth_file_path, ensure_data_dir

if TYPE_CHECKING:
    from flask import Flask

F = TypeVar("F", bound=Callable[..., object])

DEFAULT_DEMO_PASSWORD = "admin"
ADMIN_USERNAME = "admin"


def init_auth_file(auth_path: Path | None = None) -> Path:
    """
    Ensure data/ exists and create auth.json on first run.

    If the auth file is missing, writes a hash for the default demo password ``admin``.
    The plain password is never stored on disk.
    """
    path = auth_path or auth_file_path()
    if auth_path is None:
        ensure_data_dir()
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        return path

    payload = {
        "username": ADMIN_USERNAME,
        "password_hash": generate_password_hash(DEFAULT_DEMO_PASSWORD),
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    path.chmod(0o600)
    return path


def load_password_hash(auth_path: Path | None = None) -> str:
    path = auth_path or auth_file_path()
    init_auth_file(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["password_hash"]


def verify_admin_credentials(username: str, password: str, auth_path: Path | None = None) -> bool:
    if username != ADMIN_USERNAME:
        return False
    password_hash = load_password_hash(auth_path)
    return check_password_hash(password_hash, password)


def login_required(view: F) -> F:
    """Redirect unauthenticated users to the sign-in page."""

    @wraps(view)
    def wrapped(*args: object, **kwargs: object):
        if not session.get("logged_in"):
            return redirect(url_for("main.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped  # type: ignore[return-value]


def api_login_required(view: F) -> F:
    """JSON API guard: 401 when there is no session."""

    @wraps(view)
    def wrapped(*args: object, **kwargs: object):
        if not session.get("logged_in"):
            return jsonify(error="unauthorized"), 401
        return view(*args, **kwargs)

    return wrapped  # type: ignore[return-value]


def validate_csrf_token(token: str | None) -> bool:
    expected = session.get("_csrf_token")
    return bool(token and expected and token == expected)


def csrf_token() -> str:
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_hex(16)
    return session["_csrf_token"]


def register_auth_context(app: Flask) -> None:
    @app.context_processor
    def _inject_auth() -> dict[str, object]:
        from app import __version__

        return {
            "csrf_token": csrf_token,
            "logged_in": session.get("logged_in"),
            "static_v": __version__,
        }


def flash_login_failure(*, delay: bool = True) -> None:
    """Generic error to avoid username enumeration; short delay slows trivial brute force."""
    if delay:
        time.sleep(0.5)
    flash("Invalid credentials", "error")