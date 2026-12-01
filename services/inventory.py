"""
Server inventory persisted in data/servers.json (demo only).

The synthetic local server is injected in code and never stored in JSON.
Passwords are stored for SSH reconnection; never log password fields.
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.config import data_dir, ensure_data_dir

LOCAL_SERVER_ID = "local"
SERVERS_FILENAME = "servers.json"

_HOST_RE = re.compile(r"^[a-zA-Z0-9._:-]+$")

_LOOPBACK_NAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "ip6-localhost",
        "ip6-loopback",
    }
)


def normalize_host(raw: str) -> str:
    """Strip schemes, paths, and trailing :port from the host field."""
    h = raw.strip()
    for prefix in ("http://", "https://", "ssh://"):
        if h.lower().startswith(prefix):
            h = h[len(prefix) :]
    h = h.split("/")[0].strip()
    if h.startswith("[") and "]" in h:
        end = h.index("]")
        host_part = h[1:end]
        rest = h[end + 1 :]
        if rest.startswith(":") and rest[1:].isdigit():
            return host_part
        return host_part
    if h.count(":") == 1:
        left, right = h.rsplit(":", 1)
        if right.isdigit() and left.replace(".", "").isdigit():
            return left
        if right.isdigit() and left in _LOOPBACK_NAMES:
            return left
    return h


def is_loopback_host(host: str) -> bool:
    """True when the SSH target is this machine (metrics come from local /proc, not SSH)."""
    h = normalize_host(host).lower()
    if h in _LOOPBACK_NAMES:
        return True
    if h in ("::1", "0:0:0:0:0:0:0:1"):
        return True
    if h == "127.0.0.1" or h.startswith("127."):
        return True
    return False


@dataclass
class ServerRecord:
    id: str
    display_name: str
    host: str
    port: int
    username: str
    password: str | None = None
    is_local: bool = False

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "display_name": self.display_name,
            "host": self.host,
            "port": self.port,
            "username": self.username,
            "is_local": self.is_local,
        }


def local_server() -> ServerRecord:
    return ServerRecord(
        id=LOCAL_SERVER_ID,
        display_name="This machine",
        host="127.0.0.1",
        port=0,
        username="",
        password=None,
        is_local=True,
    )


def inventory_path() -> Path:
    return data_dir() / SERVERS_FILENAME


def _load_raw_records(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("servers.json must be a JSON array")
    return data


def _save_raw_records(path: Path, records: list[dict[str, Any]]) -> None:
    ensure_data_dir()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass


def _record_from_dict(item: dict[str, Any]) -> ServerRecord:
    return ServerRecord(
        id=str(item["id"]),
        display_name=str(item["display_name"]),
        host=str(item["host"]),
        port=int(item["port"]),
        username=str(item["username"]),
        password=str(item.get("password", "")),
        is_local=False,
    )


def list_servers(path: Path | None = None) -> list[ServerRecord]:
    path = path or inventory_path()
    records = [_record_from_dict(item) for item in _load_raw_records(path)]
    return [local_server(), *records]


def get_server(server_id: str, path: Path | None = None) -> ServerRecord | None:
    for srv in list_servers(path):
        if srv.id == server_id:
            return srv
    return None


class InventoryValidationError(ValueError):
    pass


def validate_remote_fields(
    display_name: str,
    host: str,
    port: int,
    username: str,
    password: str,
) -> None:
    display_name = display_name.strip()
    host = normalize_host(host)
    username = username.strip()

    if not display_name or len(display_name) > 128:
        raise InventoryValidationError("Display name is required (max 128 characters).")
    if not host or len(host) > 253:
        raise InventoryValidationError("Hostname or IP is required.")
    if not _HOST_RE.match(host):
        raise InventoryValidationError(
            "Hostname contains invalid characters (use localhost or 127.0.0.1, not a full URL)."
        )
    if not (1 <= port <= 65535):
        raise InventoryValidationError("SSH port must be between 1 and 65535.")
    loopback = is_loopback_host(host)
    if not loopback:
        if not username or len(username) > 64:
            raise InventoryValidationError("SSH username is required.")
        if not password:
            raise InventoryValidationError("SSH password is required.")
    elif username and len(username) > 64:
        raise InventoryValidationError("SSH username is too long.")


def add_server(
    display_name: str,
    host: str,
    port: int,
    username: str,
    password: str,
    path: Path | None = None,
) -> ServerRecord:
    host = normalize_host(host)
    if is_loopback_host(host):
        username = username.strip() or "local"
        password = password or "-"
    validate_remote_fields(display_name, host, port, username, password)
    path = path or inventory_path()
    records = _load_raw_records(path)
    new_id = str(uuid.uuid4())
    entry = {
        "id": new_id,
        "display_name": display_name.strip(),
        "host": host.strip(),
        "port": int(port),
        "username": username.strip(),
        "password": password,
    }
    records.append(entry)
    _save_raw_records(path, records)
    return _record_from_dict(entry)


def remove_server(server_id: str, path: Path | None = None) -> bool:
    if server_id == LOCAL_SERVER_ID:
        raise InventoryValidationError("The local machine cannot be removed.")
    path = path or inventory_path()
    records = _load_raw_records(path)
    new_records = [r for r in records if r.get("id") != server_id]
    if len(new_records) == len(records):
        return False
    _save_raw_records(path, new_records)
    return True