import re

import pytest

from app import create_app


@pytest.fixture
def app(tmp_path):
    return create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret-key-for-pytest-only",
            "DATA_DIR": str(tmp_path),
            "AUTH_FILE": str(tmp_path / "auth.json"),
        }
    )


@pytest.fixture
def client(app):
    return app.test_client()


def _csrf_from_html(html: bytes) -> str:
    match = re.search(rb'name="csrf_token" value="([^"]+)"', html)
    assert match is not None
    return match.group(1).decode()


@pytest.fixture
def auth_client(client):
    """Signed-in test client (demo admin credentials)."""

    login_page = client.get("/login")
    token = _csrf_from_html(login_page.data)
    response = client.post(
        "/login",
        data={
            "csrf_token": token,
            "username": "admin",
            "password": "admin",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    return client