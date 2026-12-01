"""HTTP routes."""

from __future__ import annotations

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
    flash_login_failure,
    init_auth_file,
    login_required,
    validate_csrf_token,
    verify_admin_credentials,
)

bp = Blueprint("main", __name__)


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
    return render_template(
        "dashboard.html",
        this_machine={
            "name": "This machine",
            "status": "up",
            "cpu": "—",
            "memory": "—",
            "net_in": "—",
            "net_out": "—",
        },
    )


@bp.get("/servers/<server_id>")
@login_required
def server_detail(server_id: str):
    return render_template(
        "server_detail.html",
        server_id=server_id,
        server_name="This machine" if server_id == "local" else "Remote server (placeholder)",
        status="up",
    )


@bp.route("/servers/add", methods=["GET", "POST"])
@login_required
def add_server():
    return render_template("add_server.html")


def bootstrap_runtime_files() -> None:
    """Create local auth and secret files on first application start."""
    init_auth_file()