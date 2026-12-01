# Demo Server Monitoring

A small local Flask app so internal teams can view Linux server health (CPU, memory, network, listening ports) from one browser UI. This repository is a **demo** intended to run only on the machine where it is started. Full behavior is described in [docs/requirements.md](docs/requirements.md).

**Demo credentials (first run):** username `admin`, password `admin`. The hash is stored in `data/auth.json`; the plain password is not saved. This setup is **not for production**.

## Run locally

The app binds **127.0.0.1** only (not `0.0.0.0`) so it is not exposed on the network.

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Start the server:

```bash
python -m app
```

Or with the Flask CLI:

```bash
export FLASK_APP=app:create_app
flask run --host=127.0.0.1 --port=5000
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). Health check: `curl http://127.0.0.1:5000/health`.

Optional session secret: `export FLASK_SECRET_KEY=...` (or `SECRET_KEY`). If unset, a random key is written once to `data/secret_key`.

**CSRF:** Sign-in and sign-out forms include a session-bound `csrf_token` (no Flask-WTF).

## Routes

| Route | Auth | Description |
| --- | --- | --- |
| `GET /health` | No | JSON `{"status": "ok"}` |
| `GET /` | No | Redirect to login or dashboard |
| `GET/POST /login` | No | Sign in (`admin` / demo password) |
| `POST /logout` | Yes | End session |
| `GET /dashboard` | Yes | Dashboard with “This machine” card |
| `GET /servers/<id>` | Yes | Server detail placeholder |
| `GET/POST /servers/add` | Yes | Add server form (save wired later) |

## Tests

```bash
pytest
```

See [docs/TESTING.md](docs/TESTING.md). CI runs `pytest` on push and pull request (`.github/workflows/ci.yml`).