import json
import re

from werkzeug.security import check_password_hash

from app.auth import (
    DEFAULT_DEMO_PASSWORD,
    init_auth_file,
    verify_admin_credentials,
)


def _csrf_from_html(html: bytes) -> str:
    match = re.search(rb'name="csrf_token" value="([^"]+)"', html)
    assert match is not None
    return match.group(1).decode()


def test_auth_file_bootstrap_uses_hash_only(tmp_path):
    auth_path = tmp_path / "auth.json"
    init_auth_file(auth_path)

    data = json.loads(auth_path.read_text(encoding="utf-8"))
    assert "password" not in data
    assert data["username"] == "admin"
    assert check_password_hash(data["password_hash"], DEFAULT_DEMO_PASSWORD)


def test_verify_admin_credentials(tmp_path):
    auth_path = tmp_path / "auth.json"
    init_auth_file(auth_path)

    assert verify_admin_credentials("admin", "admin", auth_path)
    assert not verify_admin_credentials("admin", "wrong", auth_path)
    assert not verify_admin_credentials("root", "admin", auth_path)


def test_dashboard_requires_login(client):
    response = client.get("/dashboard")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_login_success(auth_client):
    response = auth_client.get("/dashboard")
    assert response.status_code == 200
    assert b"This machine" in response.data


def test_login_failure(client):
    login_page = client.get("/login")
    token = _csrf_from_html(login_page.data)
    response = client.post(
        "/login",
        data={"csrf_token": token, "username": "admin", "password": "bad"},
    )
    assert response.status_code == 200
    assert b"Invalid credentials" in response.data


def test_login_redirect_when_already_logged_in(auth_client):
    response = auth_client.get("/login")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dashboard")


def test_logout_clears_session(auth_client):
    dashboard = auth_client.get("/dashboard")
    token = _csrf_from_html(dashboard.data)
    response = auth_client.post("/logout", data={"csrf_token": token}, follow_redirects=False)
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]

    blocked = auth_client.get("/dashboard")
    assert blocked.status_code == 302
    assert "/login" in blocked.headers["Location"]