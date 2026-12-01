"""HTTP routes."""

from __future__ import annotations

import re

from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from app.auth import (
    ADMIN_USERNAME,
    api_login_required,
    flash_login_failure,
    init_auth_file,
    login_required,
    validate_csrf_token,
    verify_admin_credentials,
)
from services.inventory import (
    LOCAL_SERVER_ID,
    InventoryValidationError,
    add_server as inventory_add,
    get_server,
    is_loopback_host,
    list_servers,
    normalize_host,
    remove_server as inventory_remove,
    validate_remote_fields,
)
from services.metrics_facade import fetch_metrics, fetch_ports
from services.ssh_metrics import validate_ssh_server

bp = Blueprint("main", __name__)

_UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.I,
)


def _valid_server_id(server_id: str) -> bool:
    return server_id == LOCAL_SERVER_ID or bool(_UUID_RE.match(server_id))


@bp.get("/health")
def health():
    return jsonify(status="ok")


@bp.get("/")
def index():
    if session.get("logged_in"):
        return redirect(url_for("main.dashboard"))
    return redirect(url_for("main.login"))


@bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("logged_in"):
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        if not validate_csrf_token(request.form.get("csrf_token")):
            flash("Invalid credentials", "error")
            return render_template("sign_in.html", username=ADMIN_USERNAME), 400

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if verify_admin_credentials(username, password):
            session.clear()
            session["logged_in"] = True
            next_url = request.args.get("next")
            if next_url and next_url.startswith("/") and not next_url.startswith("//"):
                return redirect(next_url)
            return redirect(url_for("main.dashboard"))

        flash_login_failure(delay=not current_app.config.get("TESTING"))

    return render_template("sign_in.html", username=ADMIN_USERNAME)


@bp.post("/logout")
@login_required
def logout():
    if not validate_csrf_token(request.form.get("csrf_token")):
        flash("Invalid request.", "error")
        return redirect(url_for("main.dashboard")), 400

    session.clear()
    return redirect(url_for("main.login"))


@bp.get("/dashboard")
@login_required
def dashboard():
    servers = [s.to_public_dict() for s in list_servers()]
    return render_template("dashboard.html", servers=servers)


@bp.get("/servers/<server_id>")
@login_required
def server_detail(server_id: str):
    if not _valid_server_id(server_id):
        return redirect(url_for("main.dashboard"))

    record = get_server(server_id)
    if record is None:
        flash("Server not found.", "error")
        return redirect(url_for("main.dashboard"))

    status = "up"
    return render_template(
        "server_detail.html",
        server_id=server_id,
        server_name=record.display_name,
        status=status,
        is_local=record.is_local,
    )


@bp.route("/servers/add", methods=["GET", "POST"])
@login_required
def add_server():
    if request.method == "POST":
        if not validate_csrf_token(request.form.get("csrf_token")):
            flash("Invalid request.", "error")
            return render_template("add_server.html"), 400

        display_name = request.form.get("display_name", "")
        host = normalize_host(request.form.get("hostname", ""))
        ssh_port = request.form.get("ssh_port", "22")
        username = request.form.get("ssh_username", "")
        password = request.form.get("ssh_password", "")

        try:
            port = int(ssh_port)
        except ValueError:
            port = -1

        loopback = is_loopback_host(host)
        if loopback:
            port = 22
            username = username.strip() or "local"
            password = password or "-"

        try:
            validate_remote_fields(display_name, host, port, username, password)
        except InventoryValidationError as exc:
            flash(str(exc), "error")
            return render_template("add_server.html"), 400
        if not loopback:
            probe = validate_ssh_server(host, port, username, password)
            if not probe.ok:
                flash(
                    probe.error or "SSH connection failed.",
                    "error",
                )
                return render_template("add_server.html"), 400

        try:
            inventory_add(display_name, host, port, username, password)
        except InventoryValidationError as exc:
            flash(str(exc), "error")
            return render_template("add_server.html"), 400

        if loopback:
            flash(
                "Server added. Loopback hosts use local metrics (SSH was not required).",
                "success",
            )
        else:
            flash("Server added.", "success")
        return redirect(url_for("main.dashboard"))

    return render_template("add_server.html")


@bp.post("/servers/<server_id>/remove")
@login_required
def remove_server(server_id: str):
    if not validate_csrf_token(request.form.get("csrf_token")):
        flash("Invalid request.", "error")
        return redirect(url_for("main.dashboard")), 400

    if not _valid_server_id(server_id):
        flash("Invalid server.", "error")
        return redirect(url_for("main.dashboard")), 400

    try:
        removed = inventory_remove(server_id)
    except InventoryValidationError as exc:
        flash(str(exc), "error")
        return redirect(url_for("main.dashboard")), 400

    if removed:
        flash("Server removed.", "success")
    else:
        flash("Server not found.", "error")
    return redirect(url_for("main.dashboard"))


@bp.get("/api/servers/<server_id>/metrics")
@api_login_required
def api_server_metrics(server_id: str):
    if not _valid_server_id(server_id):
        return jsonify(error="not_found"), 404
    if get_server(server_id) is None:
        return jsonify(error="not_found"), 404
    return jsonify(fetch_metrics(server_id))


@bp.get("/api/servers/<server_id>/ports")
@api_login_required
def api_server_ports(server_id: str):
    if not _valid_server_id(server_id):
        return jsonify(error="not_found"), 404
    if get_server(server_id) is None:
        return jsonify(error="not_found"), 404
    return jsonify(fetch_ports(server_id))


def bootstrap_runtime_files() -> None:
    """Create local auth and secret files on first application start."""
    init_auth_file()