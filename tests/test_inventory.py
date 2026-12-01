import json

import pytest

from services.inventory import (
    LOCAL_SERVER_ID,
    InventoryValidationError,
    add_server,
    list_servers,
    remove_server,
)


def test_list_servers_includes_local(tmp_path, monkeypatch):
    monkeypatch.setattr("services.inventory.data_dir", lambda: tmp_path)
    servers = list_servers(tmp_path / "servers.json")
    assert servers[0].id == LOCAL_SERVER_ID
    assert servers[0].is_local


def test_round_trip_inventory(tmp_path, monkeypatch):
    monkeypatch.setattr("services.inventory.data_dir", lambda: tmp_path)
    path = tmp_path / "servers.json"
    rec = add_server("Web 01", "10.0.0.5", 22, "deploy", "test-password", path=path)
    assert rec.id
    raw = json.loads(path.read_text())
    assert raw[0]["password"] == "test-password"
    assert oct(path.stat().st_mode & 0o777) == oct(0o600)

    names = [s.display_name for s in list_servers(path)]
    assert "Web 01" in names


def test_remove_rejects_local(tmp_path, monkeypatch):
    monkeypatch.setattr("services.inventory.data_dir", lambda: tmp_path)
    with pytest.raises(InventoryValidationError):
        remove_server(LOCAL_SERVER_ID, path=tmp_path / "servers.json")


def test_remove_remote(tmp_path, monkeypatch):
    monkeypatch.setattr("services.inventory.data_dir", lambda: tmp_path)
    path = tmp_path / "servers.json"
    rec = add_server("X", "host.example", 22, "u", "test-password", path=path)
    assert remove_server(rec.id, path=path) is True
    assert len(list_servers(path)) == 1


def test_validate_rejects_bad_port(tmp_path):
    with pytest.raises(InventoryValidationError):
        add_server("X", "host", 70000, "u", "pw", path=tmp_path / "servers.json")