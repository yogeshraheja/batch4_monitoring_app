# Demo Server Monitoring — Implementation TODO

Small, AI-friendly steps aligned with [requirements.md](./requirements.md). Run and deploy only on `127.0.0.1` on the machine where Cursor is running.

**How to use this list:** Complete one checkbox group at a time. Each step lists **Security**, **Docs**, and **Verify** so nothing is skipped.

---

## Phase 0 — Repo and CI skeleton (optional first if starting from empty)

- [x] **0.1** Add `.gitignore` for venv, `__pycache__`, `.env`, local `data/` or `instance/` files (config + inventory with secrets).
  - **Security:** Never commit SSH passwords, session secrets, or generated config with real hashes if you rotate them.
  - **Docs:** Comment in `.gitignore` why `data/` is ignored.
  - **Verify:** `git status` shows no secret paths tracked.

- [x] **0.2** Add GitHub Actions workflow (`.github/workflows/ci.yml`): Python 3.11+, `pip install -r requirements.txt`, `pytest`, optional `ruff` or `flake8` if added later.
  - **Security:** CI uses ephemeral runners only; no real inventory or SSH credentials in workflow files.
  - **Docs:** One-line comment at top of workflow describing trigger (`push`, `pull_request`).
  - **Verify:** Workflow passes on a minimal app that imports.

---

## Phase 1 — Project initialization and basic UI

- [x] **1.1** Create project layout: `app/` (or flat `app.py` + `templates/` + `static/`), `requirements.txt` (Flask only for now), `README.md` stub.
  - **Security:** Pin dependency versions in `requirements.txt`; no default `SECRET_KEY` in source—load from env or generate once at first run.
  - **Docs:** `README.md` — one paragraph purpose, link to `docs/requirements.md`.
  - **Verify:** `python -m venv .venv && pip install -r requirements.txt` succeeds.

- [x] **1.2** Minimal Flask app factory: bind `127.0.0.1`, port `5000`, health route `GET /health` returning JSON `{"status": "ok"}`.
  - **Security:** Do not bind `0.0.0.0` for the demo; document that in README.
  - **Docs:** `README.md` — how to run: `flask run` or `python -m app`.
  - **Verify:** `curl http://127.0.0.1:5000/health` works.

- [x] **1.3** Base template: `templates/base.html` with nav placeholder, block for content, link to `static/css/style.css`.
  - **Security:** No inline secrets; use Flask auto-escaping for all user-visible strings later.
  - **Docs:** Short comment in `base.html` for template inheritance.
  - **Verify:** A dummy page extends `base.html` and renders.

- [x] **1.4** **Basic UI (static shells):** Pages/routes with placeholder content only (no auth yet):
  - Sign-in page shell (form UI, submit disabled or no backend).
  - Dashboard shell (one static “This machine” card + empty state for more servers).
  - Server detail shell (placeholder metrics and ports table).
  - Add server shell (form fields matching PRD table).
  - **Security:** Forms use `POST` where appropriate later; for now no sensitive data in HTML.
  - **Docs:** Update `README.md` with list of routes and screenshots optional.
  - **Verify:** Manually open each route in the browser; layout is readable and card-based.

- [x] **1.5** **Styles:** `static/css/style.css` — calm background, typography, server cards, status colors (up / unreachable placeholders).
  - **Security:** N/A (static CSS).
  - **Docs:** Note color meaning in a comment at top of CSS or in README.
  - **Verify:** Dashboard shell looks acceptable on desktop.

- [x] **1.6** Wire CI: ensure `pytest` runs at least one smoke test (`test_health` or `client.get("/health")`).
  - **Security:** Tests use Flask test client with `TESTING=True` and a fixed test `SECRET_KEY`.
  - **Docs:** `README.md` — “Run tests: `pytest`”.
  - **Verify:** GitHub Actions green on push.

---

## Phase 2 — Sign-in, sessions, and unit tests

- [x] **2.1** Config module: path for local auth file (e.g. `data/auth.json` or `instance/config.json`), create `data/` on first run with restrictive permissions note in code comments.
  - **Security:** File mode `0o600` where possible; `data/` in `.gitignore`.
  - **Docs:** Document default demo credentials and that this is not for production.
  - **Verify:** First run creates hash file; plain password not in file.

- [x] **2.2** Password hashing: use `werkzeug.security` (`generate_password_hash` / `check_password_hash`). On missing auth file, write hash for default password `admin`.
  - **Security:** Only store hash; constant-time compare via Werkzeug; limit login brute-force lightly (e.g. simple delay or flash message only for demo).
  - **Docs:** Docstring on init function explaining first-run behavior.
  - **Verify:** Unit tests: correct password passes, wrong password fails.

- [x] **2.3** Sessions: `SECRET_KEY` from env var `FLASK_SECRET_KEY` or random 32-byte hex written to a local file excluded from git; `session` flag when logged in; `@login_required` decorator for protected routes.
  - **Security:** `SESSION_COOKIE_HTTPONLY=True`, `SESSION_COOKIE_SAMESITE=Lax`; secure cookie off for local HTTP demo.
  - **Docs:** README — optional `export FLASK_SECRET_KEY=...`.
  - **Verify:** Unauthenticated `GET /dashboard` redirects to sign-in.

- [x] **2.4** Sign-in route: `GET/POST /login` — username must be `admin`, password checked against hash; flash errors on failure; redirect to dashboard on success.
  - **Security:** Generic error message (“Invalid credentials”); no username enumeration.
  - **Docs:** Match behavior to PRD §6.1.
  - **Verify:** Tests for login success, failure, redirect when already logged in (optional).

- [x] **2.5** Sign-out route: `POST /logout` (or `GET` with POST-only preferred) clears session.
  - **Security:** CSRF: use Flask-WTF or a minimal CSRF token on logout/sign-in forms when POST-only (add in 2.4/2.5).
  - **Docs:** Note CSRF approach in README one line.
  - **Verify:** After logout, dashboard redirects to login.

- [x] **2.6** Replace dashboard/shell routes with protected versions; hide nav links for add/remove until later phases if not implemented yet.
  - **Security:** All monitoring and admin HTML routes behind `@login_required`.
  - **Docs:** Update README route table with “auth required”.
  - **Verify:** Full manual flow: login → dashboard → logout.

- [x] **2.7** **Unit test suite (auth):** `tests/test_auth.py` — login, logout, protected routes, default hash bootstrap (tmpdir).
  - **Security:** Tests never assert or log real production secrets.
  - **Docs:** `docs/TESTING.md` one page: how to run tests, what is mocked.
  - **Verify:** `pytest` in CI passes.

---

## Phase 3 — Local host metrics (read-only)

- [ ] **3.1** `services/local_metrics.py`: read CPU %, memory %, memory used/total, network counters from `/proc` (or `psutil` if you add it—prefer stdlib for minimal deps).
  - **Security:** Read-only file access; no shell `os.system` for metrics.
  - **Docs:** Module docstring lists data sources.
  - **Verify:** Unit tests with mocked `/proc` snippets or integration on Linux.

- [ ] **3.2** Listening ports: parse `/proc/net/tcp` (and udp if needed) into port, protocol, bind, process via `/proc/pid` when feasible.
  - **Security:** Do not expose raw `/proc` paths to users—only sanitized table fields.
  - **Docs:** Note limitations (UDP, process name may be empty without root).
  - **Verify:** Test with fixture files.

- [ ] **3.3** Network throughput: store previous counter sample in memory; on second poll (~5s apart) compute bytes/sec in and out.
  - **Security:** In-memory only; no persistent network history (out of scope).
  - **Docs:** Document interval in README.
  - **Verify:** Test delta math with fake counters.

- [ ] **3.4** JSON API (read-only): e.g. `GET /api/servers/local/metrics` and `.../ports` for AJAX refresh; session required.
  - **Security:** Same auth as pages; no open API without session.
  - **Docs:** Short API section in README or `docs/API.md`.
  - **Verify:** Tests return 401/302 when not logged in.

- [ ] **3.5** Dashboard + detail UI: bind “This machine” card and detail page to API; `static/js/dashboard.js` poll every ~5s.
  - **Security:** Fetch same-origin only; escape any dynamic HTML if not using text nodes.
  - **Docs:** Comment in JS for poll interval constant.
  - **Verify:** Acceptance: local metrics change on refresh (PRD §10).

---

## Phase 4 — Server inventory (add / remove)

- [ ] **4.1** Inventory file (e.g. `data/servers.json`): schema id, display_name, host, port, username, password; never log passwords.
  - **Security:** `0o600` file; validate host/port ranges; reject obviously invalid input.
  - **Docs:** JSON schema example in `docs/DATA.md`.
  - **Verify:** Round-trip load/save tests.

- [ ] **4.2** Always inject synthetic “local” server entry in code (not in JSON); cannot be deleted.
  - **Security:** Local entry has no SSH password field.
  - **Docs:** PRD §6.4 behavior.
  - **Verify:** Remove API rejects local id.

- [ ] **4.3** Add server form: validate required fields; on submit run SSH connectivity + metric probe before save.
  - **Security:** Sanitize display names for XSS; cap SSH port 1–65535; timeout on SSH (e.g. 10s).
  - **Docs:** Form field table matches PRD §6.3.
  - **Verify:** Failed SSH does not add row; error shown.

- [ ] **4.4** Remove server: confirmation UI; `POST` delete by id.
  - **Security:** CSRF on POST; confirm id exists and is not local.
  - **Docs:** Update user-facing README flows.
  - **Verify:** Acceptance remove test (PRD §10).

- [ ] **4.5** Dashboard lists all servers with reachability placeholder until Phase 5 polling works.
  - **Security:** Do not render SSH passwords in HTML.
  - **Docs:** N/A.
  - **Verify:** Add/remove updates card list.

- [ ] **4.6** Tests: inventory CRUD with tmpdir; mock SSH validator.
  - **Security:** Fixture passwords like `test-password` only in tests.
  - **Docs:** `docs/TESTING.md` — inventory tests.
  - **Verify:** CI green.

---

## Phase 5 — Remote metrics over SSH

- [ ] **5.1** Add `paramiko` (or similar) to `requirements.txt`; `services/ssh_metrics.py` — connect with password, run read-only commands, close session.
  - **Security:** `AutoAddPolicy` only acceptable for demo—document risk; disable agent forwarding; strict command allowlist.
  - **Docs:** List exact remote commands in `docs/SSH_COMMANDS.md`.
  - **Verify:** Integration test skipped in CI unless `SSH_TEST_HOST` secret optional (default skip).

- [ ] **5.2** Per-host timeout and isolation: failure on one host does not block others (thread pool or async with timeouts).
  - **Security:** No command injection—never interpolate user host into shell; use paramiko exec with fixed scripts.
  - **Docs:** Timeout values in README.
  - **Verify:** Test that slow host returns error card only.

- [ ] **5.3** API routes per server id for metrics and ports; dashboard/detail JS selects endpoint by id.
  - **Security:** Session required; server ids are opaque UUIDs, not path traversal.
  - **Docs:** Extend `docs/API.md`.
  - **Verify:** Mock SSH in unit tests.

- [ ] **5.4** UI: show “unreachable” / error message on card; dashboard still loads other cards.
  - **Security:** Error messages user-safe (no stack traces to browser).
  - **Docs:** Match PRD §6.2.
  - **Verify:** Manual test with bad host.

---

## Phase 6 — Polish, docs, and demo hardening

- [ ] **6.1** Read-only guarantee: audit templates—no inputs on detail/metrics except navigation and admin forms (add/remove/logout).
  - **Security:** Quick pass: no debug mode in default run; `FLASK_DEBUG=0`.
  - **Docs:** PRD acceptance §10 checklist in README.
  - **Verify:** Walk acceptance list manually.

- [ ] **6.2** `README.md` complete: install, run, sign-in, add server, limitations, security disclaimer for stored SSH passwords.
  - **Security:** Prominent “local demo only” warning.
  - **Docs:** Link `requirements.md`, `TODO.md`, `TESTING.md`.
  - **Verify:** New developer can follow README only.

- [ ] **6.3** CI: run `pytest` on every push; fail on test errors; cache pip if desired.
  - **Security:** No secrets in CI logs; optional lint job non-blocking first.
  - **Docs:** Badge in README (optional).
  - **Verify:** Green pipeline.

- [ ] **6.4** Optional: `Makefile` or `scripts/run.sh` — `venv`, `install`, `test`, `run` one-liners.
  - **Security:** Script does not echo passwords.
  - **Docs:** In README.
  - **Verify:** `./scripts/run.sh` starts app on localhost.

---

## Suggested work order (one line)

`0.x` (if needed) → **1.x (init + basic UI)** → **2.x (sign-in + tests)** → `3.x` → `4.x` → `5.x` → `6.x`

---

## Out of scope (do not add to this list)

Alerts, metric history, disk/load/uptime, edit server, multi-user auth, password change UI, production deployment, Windows monitoring — per [requirements.md](./requirements.md) §11.