import time
from pathlib import Path

import pytest

from services.local_metrics import (
    CpuSample,
    build_listening_ports,
    collect_local_metrics,
    cpu_percent_from_samples,
    network_rates,
    parse_meminfo,
    parse_net_socket_table,
    parse_proc_net_dev,
    parse_proc_stat_cpu,
    reset_local_sample_state,
)

FIXTURES = Path(__file__).parent / "fixtures" / "proc"


def test_parse_proc_stat_cpu():
    sample = parse_proc_stat_cpu((FIXTURES / "stat").read_text())
    assert sample is not None
    assert sample.total > sample.idle


def test_cpu_percent_from_samples():
    prev = CpuSample(total=1000, idle=800)
    curr = CpuSample(total=2000, idle=1500)
    pct = cpu_percent_from_samples(prev, curr)
    assert pct == pytest.approx(30.0)


def test_parse_meminfo():
    mem = parse_meminfo((FIXTURES / "meminfo").read_text())
    assert mem.total_bytes == 16384000 * 1024
    assert mem.percent == pytest.approx(50.0, rel=0.01)


def test_network_rates_delta():
    prev = parse_proc_net_dev((FIXTURES / "net_dev").read_text())
    curr = parse_proc_net_dev((FIXTURES / "net_dev2").read_text())
    rates = network_rates(prev, curr, 1.0)
    assert rates.bytes_in_per_sec == pytest.approx(10000.0)
    assert rates.bytes_out_per_sec == pytest.approx(5000.0)


def test_parse_tcp_listen_port():
    rows = parse_net_socket_table((FIXTURES / "net_tcp").read_text(), "tcp")
    assert any(r[0] == 22 for r in rows)


def test_build_listening_ports_fixture():
    ports = build_listening_ports(
        (FIXTURES / "net_tcp").read_text(),
        (FIXTURES / "net_udp").read_text(),
        resolve_process=False,
    )
    assert any(p.port == 22 and p.protocol == "tcp" for p in ports)


def test_collect_local_metrics_cpu_after_two_samples():
    reset_local_sample_state()
    call = {"n": 0}

    def reader(path: Path) -> str:
        if path.name == "stat":
            call["n"] += 1
            name = "stat2" if call["n"] > 1 else "stat"
            return (FIXTURES / name).read_text()
        if path.name == "meminfo":
            return (FIXTURES / "meminfo").read_text()
        if path.name == "dev":
            idx = "net_dev2" if call["n"] > 1 else "net_dev"
            return (FIXTURES / idx).read_text()
        raise FileNotFoundError(path)

    first = collect_local_metrics(reader=reader)
    assert first.cpu_percent is None
    time.sleep(0.01)
    second = collect_local_metrics(reader=reader)
    assert second.cpu_percent is not None
    assert second.memory_percent == pytest.approx(50.0, rel=0.01)