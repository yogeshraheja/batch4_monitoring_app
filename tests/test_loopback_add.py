import re

from services.inventory import is_loopback_host, normalize_host


def test_is_loopback_host():
    assert is_loopback_host("localhost")
    assert is_loopback_host("127.0.0.1")
    assert is_loopback_host("127.0.0.2")
    assert is_loopback_host("::1")
    assert is_loopback_host("localhost:22")
    assert is_loopback_host("http://localhost")
    assert not is_loopback_host("10.0.0.5")


def test_normalize_host():
    assert normalize_host("http://localhost/path") == "localhost"
    assert normalize_host("127.0.0.1:22") == "127.0.0.1"


def test_add_localhost_minimal_fields(auth_client, tmp_path, monkeypatch):
    monkeypatch.setattr("services.inventory.data_dir", lambda: tmp_path)
    page = auth_client.get("/servers/add")
    token = re.search(rb'name="csrf_token" value="([^"]+)"', page.data).group(1)
    response = auth_client.post(
        "/servers/add",
        data={
            "csrf_token": token.decode(),
            "display_name": "Local minimal",
            "hostname": "http://localhost",
            "ssh_port": "22",
            "ssh_username": "",
            "ssh_password": "",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Local minimal" in response.data


def test_add_localhost_without_ssh(auth_client, tmp_path, monkeypatch):
    monkeypatch.setattr("services.inventory.data_dir", lambda: tmp_path)
    page = auth_client.get("/servers/add")
    token = re.search(rb'name="csrf_token" value="([^"]+)"', page.data).group(1)
    response = auth_client.post(
        "/servers/add",
        data={
            "csrf_token": token.decode(),
            "display_name": "Local alias",
            "hostname": "localhost",
            "ssh_port": "22",
            "ssh_username": "any",
            "ssh_password": "any",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Local alias" in response.data