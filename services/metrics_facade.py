"""Resolve metrics and ports for local or remote inventory entries."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from services.inventory import LOCAL_SERVER_ID, ServerRecord, get_server, is_loopback_host
from services.local_metrics import collect_local_metrics, collect_local_ports
from services.ssh_metrics import (
    collect_remote_metrics,
    collect_remote_ports,
    metrics_to_json,
    ports_to_json,
)

_POOL = ThreadPoolExecutor(max_workers=8)
_REMOTE_METRICS_TIMEOUT = 12.0


def _use_local_collectors(record: ServerRecord) -> bool:
    return record.is_local or is_loopback_host(record.host)


def fetch_metrics(server_id: str) -> dict:
    record = get_server(server_id)
    if record is None:
        return {"error": "not_found", "reachable": False}
    if _use_local_collectors(record):
        return metrics_to_json(collect_local_metrics())
    return metrics_to_json(collect_remote_metrics(record))


def fetch_ports(server_id: str) -> dict:
    record = get_server(server_id)
    if record is None:
        return {"error": "not_found", "ports": []}
    if _use_local_collectors(record):
        return {"ports": ports_to_json(collect_local_ports()), "error": None}
    ports, err = collect_remote_ports(record)
    return {"ports": ports_to_json(ports), "error": err}


def fetch_remote_metrics_isolated(record: ServerRecord) -> dict:
    """Run remote metrics with a hard timeout so one slow host cannot block others."""
    from services.local_metrics import MetricsSnapshot, NetworkRates

    future = _POOL.submit(collect_remote_metrics, record)
    try:
        snapshot = future.result(timeout=_REMOTE_METRICS_TIMEOUT)
    except FuturesTimeoutError:
        return metrics_to_json(
            MetricsSnapshot(
                cpu_percent=None,
                memory_percent=0.0,
                memory_used_bytes=0,
                memory_total_bytes=0,
                network=NetworkRates(None, None),
                reachable=False,
                error="timed out",
            )
        )
    except Exception as exc:
        return metrics_to_json(
            MetricsSnapshot(
                cpu_percent=None,
                memory_percent=0.0,
                memory_used_bytes=0,
                memory_total_bytes=0,
                network=NetworkRates(None, None),
                reachable=False,
                error=str(exc),
            )
        )
    return metrics_to_json(snapshot)


def fetch_metrics_for_dashboard(record: ServerRecord) -> dict:
    if _use_local_collectors(record):
        return metrics_to_json(collect_local_metrics())
    return fetch_remote_metrics_isolated(record)