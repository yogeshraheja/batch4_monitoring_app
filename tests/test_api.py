from unittest.mock import patch

import pytest

from services.inventory import LOCAL_SERVER_ID, add_server


def test_api_metrics_requires_auth(client):
    response = client.get(f"/api/servers/{LOCAL_SERVER_ID}/metrics")
    assert response.status_code == 401


def test_api_metrics_local(auth_client):
    response = auth_client.get(f"/api/servers/{LOCAL_SERVER_ID}/metrics")
    assert response.status_code == 200
    data = response.get_json()
    assert data["reachable"] is True
    assert "memory_percent" in data


def test_api_ports_local(auth_client):
    response = auth_client.get(f"/api/servers/{LOCAL_SERVER_ID}/ports")
    assert response.status_code == 200
    assert "ports" in response.get_json()


def test_api_unknown_server(auth_client):
    response = auth_client.get("/api/servers/not-a-uuid/metrics")
    assert response.status_code == 404


def test_add_server_mock_ssh(auth_client, tmp_path, monkeypatch):
    monkeypatch.setattr("services.inventory.data_dir", lambda: tmp_path)
    from services.ssh_metrics import SshProbeResult

    with patch("app.routes.validate_ssh_server", return_value=SshProbeResult(ok=True)):
        page = auth_client.get("/servers/add")
        token = __import__("re").search(rb'csrf_token" value="([^"]+)"', page.data).group(1)
        response = auth_client.post(
            "/servers/add",
            data={
                "csrf_token": token.decode(),
                "display_name": "Test host",
                "hostname": "10.0.0.1",
                "ssh_port": "22",
                "ssh_username": "root",
                "ssh_password": "test-password",
            },
            follow_redirects=False,
        )
    assert response.status_code == 302


def test_remove_server_flow(auth_client, tmp_path, monkeypatch):
    monkeypatch.setattr("services.inventory.data_dir", lambda: tmp_path)
    path = tmp_path / "servers.json"
    rec = add_server("R", "h", 22, "u", "test-password", path=path)

    dash = auth_client.get("/dashboard")
    token = __import__("re").search(rb'csrf_token" value="([^"]+)"', dash.data).group(1)
    response = auth_client.post(
        f"/servers/{rec.id}/remove",
        data={"csrf_token": token.decode()},
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert b"R" not in auth_client.get("/dashboard").data