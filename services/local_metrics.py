"""
Local host metrics from Linux /proc (read-only file access; no shell).

Data sources:
  - CPU percent: `/proc/stat` ( jiffies delta between polls )
  - Memory: `/proc/meminfo` ( MemTotal, MemAvailable )
  - Network counters: `/proc/net/dev`
  - Listening ports: `/proc/net/tcp`, `/proc/net/udp`
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

PROC_ROOT = Path("/proc")

# Previous samples for delta-based metrics (in-memory only).
_prev_cpu: tuple[int, int] | None = None
_prev_net: dict[str, tuple[int, int]] | None = None
_prev_net_time: float | None = None


@dataclass
class CpuSample:
    total: int
    idle: int


@dataclass
class MemorySnapshot:
    used_bytes: int
    total_bytes: int
    percent: float


@dataclass
class NetworkRates:
    bytes_in_per_sec: float | None
    bytes_out_per_sec: float | None


@dataclass
class MetricsSnapshot:
    cpu_percent: float | None
    memory_percent: float
    memory_used_bytes: int
    memory_total_bytes: int
    network: NetworkRates
    reachable: bool = True
    error: str | None = None


@dataclass
class ListeningPort:
    port: int
    protocol: str
    bind_address: str
    process: str


def _read_text(path: Path, reader: Callable[[Path], str] | None = None) -> str:
    if reader is not None:
        return reader(path)
    return path.read_text(encoding="utf-8", errors="replace")


def parse_proc_stat_cpu(content: str) -> CpuSample | None:
    for line in content.splitlines():
        if line.startswith("cpu "):
            parts = line.split()
            if len(parts) < 5:
                return None
            values = [int(x) for x in parts[1:8]]
            idle = values[3]
            total = sum(values)
            return CpuSample(total=total, idle=idle)
    return None


def cpu_percent_from_samples(prev: CpuSample, curr: CpuSample) -> float:
    total_delta = curr.total - prev.total
    idle_delta = curr.idle - prev.idle
    if total_delta <= 0:
        return 0.0
    usage = 100.0 * (1.0 - (idle_delta / total_delta))
    return max(0.0, min(100.0, usage))


def parse_meminfo(content: str) -> MemorySnapshot:
    mem_total = 0
    mem_available = 0
    for line in content.splitlines():
        if line.startswith("MemTotal:"):
            mem_total = int(line.split()[1]) * 1024
        elif line.startswith("MemAvailable:"):
            mem_available = int(line.split()[1]) * 1024
    if mem_total <= 0:
        return MemorySnapshot(used_bytes=0, total_bytes=0, percent=0.0)
    used = mem_total - mem_available
    percent = 100.0 * used / mem_total
    return MemorySnapshot(used_bytes=used, total_bytes=mem_total, percent=percent)


def parse_proc_net_dev(content: str) -> dict[str, tuple[int, int]]:
    """Return interface -> (bytes_received, bytes_transmitted)."""
    totals: dict[str, tuple[int, int]] = {}
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("Inter-") or line.startswith(" face"):
            continue
        if ":" not in line:
            continue
        iface, rest = line.split(":", 1)
        iface = iface.strip()
        cols = rest.split()
        if len(cols) < 9:
            continue
        try:
            rx = int(cols[0])
            tx = int(cols[8])
        except ValueError:
            continue
        if iface == "lo":
            continue
        totals[iface] = (rx, tx)
    return totals


def aggregate_net_bytes(by_iface: dict[str, tuple[int, int]]) -> tuple[int, int]:
    rx = sum(v[0] for v in by_iface.values())
    tx = sum(v[1] for v in by_iface.values())
    return rx, tx


def network_rates(
    prev: dict[str, tuple[int, int]],
    curr: dict[str, tuple[int, int]],
    elapsed: float,
) -> NetworkRates:
    if elapsed <= 0:
        return NetworkRates(bytes_in_per_sec=None, bytes_out_per_sec=None)
    prev_rx, prev_tx = aggregate_net_bytes(prev)
    curr_rx, curr_tx = aggregate_net_bytes(curr)
    return NetworkRates(
        bytes_in_per_sec=max(0.0, (curr_rx - prev_rx) / elapsed),
        bytes_out_per_sec=max(0.0, (curr_tx - prev_tx) / elapsed),
    )


def _hex_ip_to_str(hex_ip: str) -> str:
    if len(hex_ip) != 8:
        return hex_ip
    try:
        h = int(hex_ip, 16)
        return ".".join(str((h >> (8 * i)) & 0xFF) for i in range(4))
    except ValueError:
        return "0.0.0.0"


def parse_net_socket_table(content: str, protocol: str) -> list[tuple[int, str, str]]:
    """
    Return list of (port, bind_address, inode) for LISTENING sockets (TCP state 0A).
    UDP has no listen state; include bound local ports (non-zero).
    """
    rows: list[tuple[int, str, str]] = []
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("sl"):
            continue
        parts = line.split()
        if len(parts) < 10:
            continue
        local_addr = parts[1]
        state = parts[3]
        inode = parts[9]
        if ":" not in local_addr:
            continue
        ip_hex, port_hex = local_addr.split(":", 1)
        try:
            port = int(port_hex, 16)
        except ValueError:
            continue
        bind = _hex_ip_to_str(ip_hex)
        if protocol == "tcp":
            if state != "0A":
                continue
        else:
            if port == 0:
                continue
        rows.append((port, bind, inode))
    return rows


def _inode_pid_map(proc_root: Path = PROC_ROOT) -> dict[str, int]:
    """Map socket inode string -> one pid (first match). Single /proc scan."""
    mapping: dict[str, int] = {}
    if not proc_root.is_dir():
        return mapping
    for entry in proc_root.iterdir():
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        fd_dir = entry / "fd"
        if not fd_dir.is_dir():
            continue
        try:
            for fd in fd_dir.iterdir():
                try:
                    target = os.readlink(fd)
                except OSError:
                    continue
                if not target.startswith("socket:["):
                    continue
                inode = target[8:-1]
                mapping.setdefault(inode, pid)
        except OSError:
            continue
    return mapping


def _pid_command(pid: int, proc_root: Path = PROC_ROOT) -> str:
    cmdline = proc_root / str(pid) / "cmdline"
    try:
        raw = cmdline.read_bytes()
    except OSError:
        return ""
    if not raw:
        comm = proc_root / str(pid) / "comm"
        try:
            return comm.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            return ""
    return raw.replace(b"\x00", b" ").decode("utf-8", errors="replace").strip()


def build_listening_ports(
    tcp_content: str,
    udp_content: str,
    proc_root: Path = PROC_ROOT,
    *,
    resolve_process: bool = True,
) -> list[ListeningPort]:
    seen: set[tuple[int, str, str]] = set()
    ports: list[ListeningPort] = []
    inode_map = _inode_pid_map(proc_root) if resolve_process else {}

    for protocol, content in (("tcp", tcp_content), ("udp", udp_content)):
        for port, bind, inode in parse_net_socket_table(content, protocol):
            key = (port, protocol, bind)
            if key in seen:
                continue
            seen.add(key)
            process = ""
            if resolve_process:
                pid = inode_map.get(inode)
                if pid is not None:
                    process = _pid_command(pid, proc_root=proc_root)
            ports.append(
                ListeningPort(
                    port=port,
                    protocol=protocol,
                    bind_address=bind,
                    process=process,
                )
            )

    ports.sort(key=lambda p: (p.port, p.protocol))
    return ports


def collect_local_metrics(
    *,
    proc_root: Path = PROC_ROOT,
    reader: Callable[[Path], str] | None = None,
) -> MetricsSnapshot:
    global _prev_cpu, _prev_net, _prev_net_time

    try:
        stat = parse_proc_stat_cpu(_read_text(proc_root / "stat", reader))
        mem = parse_meminfo(_read_text(proc_root / "meminfo", reader))
        net_map = parse_proc_net_dev(_read_text(proc_root / "net" / "dev", reader))
    except OSError as exc:
        return MetricsSnapshot(
            cpu_percent=None,
            memory_percent=0.0,
            memory_used_bytes=0,
            memory_total_bytes=0,
            network=NetworkRates(None, None),
            reachable=False,
            error=str(exc),
        )

    cpu_percent: float | None = None
    if stat is not None:
        if _prev_cpu is not None:
            prev = CpuSample(total=_prev_cpu[0], idle=_prev_cpu[1])
            cpu_percent = cpu_percent_from_samples(prev, stat)
        _prev_cpu = (stat.total, stat.idle)

    now = time.monotonic()
    net_rates = NetworkRates(None, None)
    if _prev_net is not None and _prev_net_time is not None:
        net_rates = network_rates(_prev_net, net_map, now - _prev_net_time)
    _prev_net = net_map
    _prev_net_time = now

    return MetricsSnapshot(
        cpu_percent=cpu_percent,
        memory_percent=round(mem.percent, 1),
        memory_used_bytes=mem.used_bytes,
        memory_total_bytes=mem.total_bytes,
        network=net_rates,
    )


def collect_local_ports(
    *,
    proc_root: Path = PROC_ROOT,
    reader: Callable[[Path], str] | None = None,
) -> list[ListeningPort]:
    try:
        tcp = _read_text(proc_root / "net" / "tcp", reader)
        udp = _read_text(proc_root / "net" / "udp", reader)
    except OSError:
        return []
    return build_listening_ports(tcp, udp, proc_root=proc_root)


def reset_local_sample_state() -> None:
    """Clear in-memory counters (for tests)."""
    global _prev_cpu, _prev_net, _prev_net_time
    _prev_cpu = None
    _prev_net = None
    _prev_net_time = None