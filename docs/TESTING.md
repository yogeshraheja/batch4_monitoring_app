# Testing

## Run the suite

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
```

Continuous integration runs the same command on each push and pull request.

## Layout

| File | Purpose |
| --- | --- |
| `tests/conftest.py` | Flask app with `TESTING=True`, isolated `tmp_path` for `data/` |
| `tests/test_health.py` | Public `/health` and authenticated dashboard smoke |
| `tests/test_auth.py` | Login, logout, protected routes, auth file bootstrap |
| `tests/test_import.py` | Package import smoke |

## What is mocked or isolated

- **No real secrets:** tests use a fixed `SECRET_KEY` and a temporary directory for `auth.json`.
- **No network or SSH:** auth and routes are exercised with the Flask test client only.
- **Auth bootstrap:** `DATA_DIR` and `AUTH_FILE` point at pytest `tmp_path` so the repo `data/` folder is never touched.

Brute-force delay on failed login is disabled when `TESTING=True` so unit tests stay fast.