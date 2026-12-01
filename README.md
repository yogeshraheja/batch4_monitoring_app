# Demo Server Monitoring

A small local Flask app so internal teams can view Linux server health (CPU, memory, network, listening ports) from one browser UI.

> **Local demo only** — binds to `127.0.0.1`, stores SSH passwords in plain text in `data/servers.json`, and uses a single shared `admin` account. **Do not deploy to production or expose on a network.**

Full behavior: [docs/requirements.md](docs/requirements.md) · Implementation checklist: [docs/TODO.md](docs/TODO.md) · Tests: [docs/TESTING.md](docs/TESTING.md) · API: [docs/API.md](docs/API.md)

**Demo credentials (first run):** username `admin`, password `admin` (hash in `data/auth.json`).

## Install and run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Start (default `127.0.0.1:5000`, `FLASK_DEBUG=0`):

```bash
python -m app
# or: make run
# or: ./scripts/run.sh
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). Health: `curl http://127.0.0.1:5000/health`.

Optional: `export FLASK_SECRET_KEY=...` (else `data/secret_key` is created once).

Metrics and ports refresh about every **5 seconds** in the browser (see `POLL_INTERVAL_MS` in `app/static/js/metrics.js`).

## Usage

1. Sign in as `admin` / `admin`.
2. Dashboard shows **This machine** plus any added servers.
3. **Add server** — validates SSH, then stores connection details locally.
4. **Remove** — remote servers only; local machine always remains.
5. Click a server for detail metrics and listening ports (read-only).

## Routes

| Route | Auth | Description |
| --- | --- | --- |
| `GET /health` | No | JSON `{"status": "ok"}` |
| `GET/POST /login`, `POST /logout` | Mixed | Session auth (CSRF on POST) |
| `GET /dashboard` | Yes | Server cards with live metrics |
| `GET /servers/<id>` | Yes | Detail + ports table |
| `GET/POST /servers/add` | Yes | Add remote Linux server |
| `POST /servers/<id>/remove` | Yes | Remove remote server |
| `GET /api/servers/<id>/metrics` | Yes | JSON metrics |
| `GET /api/servers/<id>/ports` | Yes | JSON listening ports |

## Security notes

- SSH passwords live in `data/servers.json` (`0600`) for reconnects — acceptable **only** for this demo.
- Remote metrics use a fixed SSH command allowlist ([docs/SSH_COMMANDS.md](docs/SSH_COMMANDS.md)).
- Monitoring pages are read-only except add/remove/logout.

## Tests

```bash
pytest
```

CI runs on push/PR (`.github/workflows/ci.yml`).

## Acceptance checklist (PRD §10)

- [ ] Signed-out visitors see sign-in only.
- [ ] Valid `admin` login opens dashboard; wrong password fails.
- [ ] Local CPU/memory/network update on ~5s refresh.
- [ ] Add reachable host → card appears with metrics; bad SSH → error, no row.
- [ ] Remove remote host; local machine remains.
- [ ] Detail/metrics pages have no controls that edit metric data.