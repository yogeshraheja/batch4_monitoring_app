"""
Remote Linux metrics over SSH (read-only fixed commands; demo AutoAddPolicy).

See docs/SSH_COMMANDS.md for the exact remote command allowlist.
"""

from __future__ import annotations

import socket
import time
from dataclasses import dataclass
from typing import Callable

import paramiko

from services.inventory import ServerRecord
from services.local_metrics import (
    ListeningPort,
    MetricsSnapshot,
    NetworkRates,
    build_listening_ports,
    cpu_percent_from_samples,
    network_rates,
    parse_meminfo,
    parse_proc_net_dev,
    parse_proc_stat_cpu,
    CpuSample,
)

SSH_TIMEOUT_SEC = 10.0
PROBE_TIMEOUT_SEC = 10.0

# Fixed commands only — never interpolate user host/name into the shell string.
REMOTE_COMMANDS = {
    "stat": "head -n1 /proc/stat",
    "meminfo": "grep -E '^(MemTotal|MemAvailable):' /proc/meminfo",
    "net_dev": "cat /proc/net/dev",
    "tcp": "cat /proc/net/tcp",
    "udp": "cat /proc/net/udp",
    "uptime_probe": "cat /proc/uptime",
}

_prev_remote_cpu: dict[str, tuple[int, int]] = {}
_prev_remote_net: dict[str, dict[str, tuple[int, int]]] = {}
_prev_remote_net_time: dict[str, float] = {}


@dataclass
class SshProbeResult:
    ok: bool
    error: str | None = None


def _exec_readonly(client: paramiko.SSHClient, command: str) -> str:
    if command not in REMOTE_COMMANDS.values():
        raise ValueError("command not in allowlist")
    _stdin, stdout, stderr = client.exec_command(command, timeout=SSH_TIMEOUT_SEC)
    exit_status = stdout.channel.recv_exit_status()
    out = stdout.read().decode("utf-8", errors="replace")
    if exit_status != 0:
        err = stderr.read().decode("utf-8", errors="replace").strip()
        raise RuntimeError(err or f"command failed with status {exit_status}")
    return out


def _connect(record: ServerRecord, *, timeout: float = SSH_TIMEOUT_SEC) -> paramiko.SSHClient:
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(
        hostname=record.host,
        port=record.port,
        username=record.username,
        password=record.password or "",
        timeout=timeout,
        banner_timeout=timeout,
        auth_timeout=timeout,
        allow_agent=False,
        look_for_keys=False,
    )
    transport = client.get_transport()
    if transport is not None:
        transport.set_keepalive(30)
    return client


def validate_ssh_server(
    host: str,
    port: int,
    username: str,
    password: str,
    *,
    connect_fn: Callable[..., paramiko.SSHClient] | None = None,
) -> SshProbeResult:
    """SSH connectivity plus read-only metric probe before saving inventory."""
    record = ServerRecord(
        id="probe",
        display_name="probe",
        host=host,
        port=port,
        username=username,
        password=password,
    )
    connect = connect_fn or _connect
    client: paramiko.SSHClient | None = None
    try:
        client = connect(record, timeout=PROBE_TIMEOUT_SEC)
        _exec_readonly(client, REMOTE_COMMANDS["uptime_probe"])
        _exec_readonly(client, REMOTE_COMMANDS["stat"])
        _exec_readonly(client, REMOTE_COMMANDS["meminfo"])
        return SshProbeResult(ok=True)
    except (paramiko.SSHException, socket.error, OSError, RuntimeError) as exc:
        return SshProbeResult(ok=False, error=str(exc))
    finally:
        if client is not None:
            client.close()


def collect_remote_metrics(record: ServerRecord) -> MetricsSnapshot:
    client: paramiko.SSHClient | None = None
    key = record.id
    try:
        client = _connect(record)
        stat = parse_proc_stat_cpu(_exec_readonly(client, REMOTE_COMMANDS["stat"]))
        mem = parse_meminfo(_exec_readonly(client, REMOTE_COMMANDS["meminfo"]))
        net_map = parse_proc_net_dev(_exec_readonly(client, REMOTE_COMMANDS["net_dev"]))
    except (paramiko.SSHException, socket.error, OSError, RuntimeError) as exc:
        return MetricsSnapshot(
            cpu_percent=None,
            memory_percent=0.0,
            memory_used_bytes=0,
            memory_total_bytes=0,
            network=NetworkRates(None, None),
            reachable=False,
            error=str(exc),
        )
    finally:
        if client is not None:
            client.close()

    cpu_percent: float | None = None
    if stat is not None:
        prev = _prev_remote_cpu.get(key)
        if prev is not None:
            cpu_percent = cpu_percent_from_samples(
                CpuSample(total=prev[0], idle=prev[1]),
                stat,
            )
        _prev_remote_cpu[key] = (stat.total, stat.idle)

    now = time.monotonic()
    net_rates = NetworkRates(None, None)
    prev_net = _prev_remote_net.get(key)
    prev_time = _prev_remote_net_time.get(key)
    if prev_net is not None and prev_time is not None:
        net_rates = network_rates(prev_net, net_map, now - prev_time)
    _prev_remote_net[key] = net_map
    _prev_remote_net_time[key] = now

    return MetricsSnapshot(
        cpu_percent=cpu_percent,
        memory_percent=round(mem.percent, 1),
        memory_used_bytes=mem.used_bytes,
        memory_total_bytes=mem.total_bytes,
        network=net_rates,
    )


def collect_remote_ports(record: ServerRecord) -> tuple[list[ListeningPort], str | None]:
    client: paramiko.SSHClient | None = None
    try:
        client = _connect(record)
        tcp = _exec_readonly(client, REMOTE_COMMANDS["tcp"])
        udp = _exec_readonly(client, REMOTE_COMMANDS["udp"])
        return build_listening_ports(tcp, udp, resolve_process=False), None
    except (paramiko.SSHException, socket.error, OSError, RuntimeError) as exc:
        return [], str(exc)
    finally:
        if client is not None:
            client.close()


def reset_remote_sample_state() -> None:
    _prev_remote_cpu.clear()
    _prev_remote_net.clear()
    _prev_remote_net_time.clear()


def format_bytes_per_sec(value: float | None) -> str:
    if value is None:
        return "—"
    if value < 1024:
        return f"{value:.0f} B/s"
    if value < 1024 * 1024:
        return f"{value / 1024:.1f} KB/s"
    return f"{value / (1024 * 1024):.1f} MB/s"


def format_memory(used: int, total: int) -> str:
    def _gb(n: int) -> str:
        return f"{n / (1024**3):.2f} GB"

    return f"{_gb(used)} / {_gb(total)}"


def metrics_to_json(snapshot: MetricsSnapshot) -> dict:
    return {
        "reachable": snapshot.reachable,
        "error": snapshot.error,
        "cpu_percent": snapshot.cpu_percent,
        "memory_percent": snapshot.memory_percent,
        "memory_used_bytes": snapshot.memory_used_bytes,
        "memory_total_bytes": snapshot.memory_total_bytes,
        "network_in_bytes_per_sec": snapshot.network.bytes_in_per_sec,
        "network_out_bytes_per_sec": snapshot.network.bytes_out_per_sec,
    }


def ports_to_json(ports: list[ListeningPort]) -> list[dict]:
    return [
        {
            "port": p.port,
            "protocol": p.protocol,
            "bind_address": p.bind_address,
            "process": p.process,
        }
        for p in ports
    ]