# Testing

## Run the suite

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
```

CI runs the same on each push and pull request.

## Layout

| File | Purpose |
| --- | --- |
| `tests/conftest.py` | Flask app with `TESTING=True`, isolated `tmp_path` for `data/` |
| `tests/test_health.py` | `/health` and dashboard smoke |
| `tests/test_auth.py` | Login, logout, protected routes, auth bootstrap |
| `tests/test_local_metrics.py` | `/proc` parsers, CPU/net deltas (fixtures) |
| `tests/test_inventory.py` | Inventory CRUD in `tmpdir` |
| `tests/test_api.py` | JSON API auth + add/remove with mocked SSH |
| `tests/test_ssh_metrics.py` | SSH probe with mocked Paramiko |
| `tests/test_import.py` | Package import smoke |

## What is mocked or isolated

- **No real secrets in assertions:** fixed `SECRET_KEY`, demo passwords only in tests.
- **No live SSH in CI:** `validate_ssh_server` / Paramiko mocked; optional live test only if you set `SSH_TEST_HOST` locally (not wired in CI by default).
- **`/proc` fixtures:** under `tests/fixtures/proc/` for unit tests.
- **Auth bootstrap:** `DATA_DIR` points at pytest `tmp_path`.

Brute-force delay on failed login is off when `TESTING=True`.