from unittest.mock import MagicMock, patch

from services.ssh_metrics import SshProbeResult, validate_ssh_server


class _FakeStdout:
    def __init__(self, text: str):
        self._text = text
        self.channel = MagicMock(recv_exit_status=MagicMock(return_value=0))

    def read(self):
        return self._text.encode()


def test_validate_ssh_success():
    client = MagicMock()
    client.exec_command.side_effect = [
        (None, _FakeStdout("123 456"), MagicMock(read=MagicMock(return_value=b""))),
        (None, _FakeStdout("cpu  1 0 0 100 0 0 0 0 0 0"), MagicMock(read=MagicMock(return_value=b""))),
        (
            None,
            _FakeStdout("MemTotal: 1024 kB\nMemAvailable: 512 kB\n"),
            MagicMock(read=MagicMock(return_value=b"")),
        ),
    ]

    def connect_fn(record, timeout=10.0):
        return client

    result = validate_ssh_server("host", 22, "user", "test-password", connect_fn=connect_fn)
    assert result == SshProbeResult(ok=True)


def test_validate_ssh_failure():
    def connect_fn(record, timeout=10.0):
        raise OSError("connection refused")

    result = validate_ssh_server("host", 22, "user", "test-password", connect_fn=connect_fn)
    assert result.ok is False