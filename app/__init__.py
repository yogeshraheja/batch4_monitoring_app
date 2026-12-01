"""Demo server monitoring — local Flask app."""

from __future__ import annotations

from flask import Flask

from app.auth import register_auth_context
from app.config import resolve_secret_key
from app.routes import bootstrap_runtime_files, bp

__version__ = "0.6.0"


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )

    testing = bool(test_config and test_config.get("TESTING"))
    defaults = {
        "TESTING": testing,
        "SECRET_KEY": resolve_secret_key(testing=testing),
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SECURE": False,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "TEMPLATES_AUTO_RELOAD": not testing,
    }
    app.config.from_mapping(defaults)

    if test_config is not None:
        app.config.update(test_config)

    register_auth_context(app)
    app.register_blueprint(bp)

    if not app.config.get("SKIP_AUTH_BOOTSTRAP"):
        with app.app_context():
            bootstrap_runtime_files()

    return app