#!/usr/bin/env python3
"""Flask storefront and order manager for the Fada-or-livesta shop."""

from __future__ import annotations

import hmac
import os
import secrets
from functools import wraps
from pathlib import Path
from typing import Any, Callable

from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)

from fada.store import DataStore, NotFoundError
from fada.validation import ORDER_STATUSES, ValidationError

BASE_DIR = Path(__file__).resolve().parent


def create_app(
    data_dir: str | os.PathLike[str] | None = None,
    admin_password: str | None = None,
    secret_key: str | None = None,
    testing: bool = False,
) -> Flask:
    """Create the application.

    ``data_dir`` defaults to ``FADA_DATA_DIR`` or the repository root, so the
    original JSON files in the repository keep working.
    """
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
    )
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=1_000_000,
    )
    if testing:
        app.config["TESTING"] = True

    app.config["SECRET_KEY"] = (
        secret_key or os.environ.get("FADA_SECRET_KEY") or secrets.token_hex(32)
    )
    app.config["DATA_DIR"] = Path(
        data_dir or os.environ.get("FADA_DATA_DIR") or BASE_DIR
    )
    app.config["ADMIN_PASSWORD"] = (
        admin_password
        if admin_password is not None
        else os.environ.get("FADA_ADMIN_PASSWORD", "")
    )
    app.config["STORE"] = DataStore(app.config["DATA_DIR"])

    # ── Template helpers ──────────────────────────────────────────────────

    def csrf_token() -> str:
        token = session.get("_csrf_token")
        if not token:
            token = secrets.token_urlsafe(24)
            session["_csrf_token"] = token
        return token

    app.jinja_env.globals["csrf_token"] = csrf_token
    app.jinja_env.globals["order_statuses"] = ORDER_STATUSES

    @app.template_filter("media_url")
    def media_url(path: str | None) -> str:
        if not path:
            return url_for("static", filename="img/placeholder.svg")
        if str(path).startswith(("http://", "https://")):
            return str(path)
        return url_for("media", filename=str(path).lstrip("/"))

    @app.template_filter("price")
    def format_price(value: Any) -> str:
        if value in (None, ""):
            return "Ціна за запитом"
        try:
            number = float(value)
        except (TypeError, ValueError):
            return str(value)
        if number.is_integer():
            return f"{int(number)} ₴"
        return f"{number:.2f} ₴"

    def check_csrf() -> None:
        expected = session.get("_csrf_token", "")
        supplied = request.form.get("csrf_token", "")
        if not expected or not supplied or not hmac.compare_digest(expected, supplied):
            abort(400, description="Invalid CSRF token")

    def admin_required(view: Callable) -> Callable:
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not session.get("is_admin"):
                return redirect(url_for("admin_login", next=request.path))
            return view(*args, **kwargs)

        return wrapped

    def request_payload() -> dict[str, Any]:
        if request.is_json:
            payload = request.get_json(silent=True)
            return payload if isinstance(payload, dict) else {}
        return request.form.to_dict()

    # ── Storefront ────────────────────────────────────────────────────────

    @app.get("/")
    def index():
        store: DataStore = app.config["STORE"]
        active_type = request.args.get("type", "").strip().lower()
        query = request.args.get("q", "").strip()
        products = store.list_products(kind=active_type or None, query=query or None)
        return render_template(
            "index.html",
            products=products,
            types=store.product_types(),
            active_type=active_type,
            query=query,
        )

    @app.get("/product/<product_id>")
    def product_detail(product_id: str):
        store: DataStore = app.config["STORE"]
        product = store.get_product(product_id)
        messages = store.list_messages(product_id)
        return render_template("product.html", product=product, messages=messages)

    @app.get("/media/<path:filename>")
    def media(filename: str):
        return send_from_directory(str(app.config["DATA_DIR"]), filename)

    # ── Public JSON API ───────────────────────────────────────────────────

    @app.get("/api/products")
    def api_products():
        store: DataStore = app.config["STORE"]
        products = store.list_products(
            kind=request.args.get("type") or None,
            query=request.args.get("q") or None,
        )
        return jsonify({"ok": True, "count": len(products), "products": products})

    @app.get("/api/products/<product_id>")
    def api_product(product_id: str):
        store: DataStore = app.config["STORE"]
        return jsonify({"ok": True, "product": store.get_product(product_id)})

    @app.post("/api/orders")
    def api_create_order():
        store: DataStore = app.config["STORE"]
        payload = request_payload()
        try:
            order = store.create_order(payload)
        except ValidationError as exc:
            if request.is_json:
                return jsonify({"ok": False, "error": str(exc)}), 400
            flash(str(exc), "error")
            return redirect(request.referrer or url_for("index"), code=303)
        except NotFoundError:
            if request.is_json:
                return jsonify({"ok": False, "error": "product not found"}), 404
            flash("Товар не знайдено", "error")
            return redirect(url_for("index"), code=303)
        if request.is_json:
            return jsonify({"ok": True, "order": order}), 201
        flash("Замовлення прийнято. Ми зв'яжемося з вами найближчим часом.", "success")
        return redirect(url_for("product_detail", product_id=order["productId"]), code=303)

    @app.post("/api/messages")
    def api_create_message():
        store: DataStore = app.config["STORE"]
        payload = request_payload()
        try:
            message = store.create_message(payload)
        except ValidationError as exc:
            if request.is_json:
                return jsonify({"ok": False, "error": str(exc)}), 400
            flash(str(exc), "error")
            return redirect(request.referrer or url_for("index"), code=303)
        except NotFoundError:
            if request.is_json:
                return jsonify({"ok": False, "error": "product not found"}), 404
            flash("Товар не знайдено", "error")
            return redirect(url_for("index"), code=303)
        if request.is_json:
            return jsonify({"ok": True, "message": message}), 201
        flash("Повідомлення додано.", "success")
        return redirect(url_for("product_detail", product_id=message["productId"]), code=303)

    @app.get("/api/health")
    def api_health():
        return jsonify({"ok": True})

    # ── Admin auth ────────────────────────────────────────────────────────

    @app.route("/admin/login", methods=["GET", "POST"])
    def admin_login():
        configured = bool(app.config.get("ADMIN_PASSWORD"))
        if not configured:
            return render_template("admin_login.html", admin_available=False), 503
        if request.method == "POST":
            check_csrf()
            password = request.form.get("password", "")
            if hmac.compare_digest(password, str(app.config["ADMIN_PASSWORD"])):
                session.clear()
                session["is_admin"] = True
                session["_csrf_token"] = secrets.token_urlsafe(24)
                return redirect(url_for("admin_dashboard"))
            flash("Невірний пароль", "error")
        return render_template("admin_login.html", admin_available=True)

    @app.post("/admin/logout")
    def admin_logout():
        check_csrf()
        session.clear()
        return redirect(url_for("index"))

    # ── Admin dashboard ───────────────────────────────────────────────────

    @app.get("/admin")
    @admin_required
    def admin_dashboard():
        store: DataStore = app.config["STORE"]
        return render_template(
            "admin.html",
            orders=store.list_orders(),
            products=store.list_products(),
            stats=store.stats(),
        )

    @app.post("/admin/orders/<order_id>")
    @admin_required
    def admin_update_order(order_id: str):
        check_csrf()
        store: DataStore = app.config["STORE"]
        try:
            store.update_order(
                order_id,
                {
                    "status": request.form.get("status", ""),
                    "response": request.form.get("response", ""),
                },
            )
            flash("Замовлення оновлено", "success")
        except (ValidationError, NotFoundError) as exc:
            flash(str(exc), "error")
        return redirect(url_for("admin_dashboard") + "#orders")

    @app.route("/admin/products/new", methods=["GET", "POST"])
    @admin_required
    def admin_product_new():
        store: DataStore = app.config["STORE"]
        if request.method == "POST":
            check_csrf()
            try:
                store.create_product(request.form.to_dict())
                flash("Товар додано", "success")
                return redirect(url_for("admin_dashboard") + "#products")
            except ValidationError as exc:
                flash(str(exc), "error")
        return render_template(
            "admin_product.html",
            product=None,
            product_types=store.product_types(),
        )

    @app.route("/admin/products/<product_id>/edit", methods=["GET", "POST"])
    @admin_required
    def admin_product_edit(product_id: str):
        store: DataStore = app.config["STORE"]
        product = store.get_product(product_id)
        if request.method == "POST":
            check_csrf()
            try:
                store.update_product(product_id, request.form.to_dict())
                flash("Товар оновлено", "success")
                return redirect(url_for("admin_dashboard") + "#products")
            except ValidationError as exc:
                flash(str(exc), "error")
        return render_template(
            "admin_product.html",
            product=product,
            product_types=store.product_types(),
        )

    @app.post("/admin/products/<product_id>/delete")
    @admin_required
    def admin_product_delete(product_id: str):
        check_csrf()
        store: DataStore = app.config["STORE"]
        try:
            store.delete_product(product_id)
            flash("Товар видалено", "success")
        except (ValidationError, NotFoundError) as exc:
            flash(str(exc), "error")
        return redirect(url_for("admin_dashboard") + "#products")

    # ── Errors and headers ────────────────────────────────────────────────

    @app.errorhandler(NotFoundError)
    def on_not_found(exc: NotFoundError):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "not found"}), 404
        return render_template("error.html", code=404, message="Сторінку не знайдено"), 404

    @app.errorhandler(400)
    def on_bad_request(exc):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": getattr(exc, "description", "bad request")}), 400
        return render_template("error.html", code=400, message="Некоректний запит"), 400

    @app.errorhandler(404)
    def on_404(_exc):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "not found"}), 404
        return render_template("error.html", code=404, message="Сторінку не знайдено"), 404

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("X-Frame-Options", "DENY")
        return response

    return app


app = create_app()


if __name__ == "__main__":
    host = os.environ.get("FADA_HOST", "127.0.0.1")
    port = int(os.environ.get("FADA_PORT", "5000"))
    debug = os.environ.get("FADA_DEBUG") == "1"
    if not app.config.get("ADMIN_PASSWORD"):
        print("Warning: FADA_ADMIN_PASSWORD is not set; /admin is disabled.")
    app.run(host=host, port=port, debug=debug)
