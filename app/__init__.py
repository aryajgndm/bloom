"""Flask application factory, CSRF enforcement, security headers, and PWA routes."""

import os
import secrets

from flask import Flask, abort, g, request, send_from_directory, session

from app import strings
from app.db import close_db, get_db


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the InspireMinds Flask application."""
    app = Flask(__name__, instance_relative_config=False)

    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    default_db = os.path.join(root_dir, "data", "app.db")
    secret = os.environ.get("SECRET_KEY") or "dev-only-change-in-prod-inspireminds"
    is_debug = os.environ.get("FLASK_DEBUG") == "1"

    app.config.from_mapping(
        SECRET_KEY=secret,
        DATABASE=default_db,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=not is_debug and os.environ.get("FLASK_ENV") == "production",
        TESTING=False,
    )

    if test_config is not None:
        app.config.update(test_config)

    app.teardown_appcontext(close_db)

    def get_csrf_token() -> str:
        token = session.get("_csrf_token")
        if not token:
            token = secrets.token_urlsafe(32)
            session["_csrf_token"] = token
        return token

    @app.context_processor
    def inject_globals():
        return {"strings": strings, "csrf_token": get_csrf_token}

    @app.before_request
    def load_user_and_check_csrf():
        if request.method == "POST":
            expected = session.get("_csrf_token")
            submitted = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
            if not expected or not submitted or not secrets.compare_digest(expected, submitted):
                abort(400, description="Invalid or missing CSRF token.")

        user_id = session.get("user_id")
        if user_id is None:
            g.user = None
        else:
            db = get_db()
            g.user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if g.user is None:
                session.clear()

    @app.after_request
    def add_security_headers(response):
        response.headers["Content-Security-Policy"] = "default-src 'self'"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    from app import admin, auth, consent, discover, export, habits, practise, progress, safety, weekly

    app.register_blueprint(auth.bp)
    app.register_blueprint(consent.bp)
    app.register_blueprint(discover.bp)
    app.register_blueprint(practise.bp)
    app.register_blueprint(habits.bp)
    app.register_blueprint(progress.bp)
    app.register_blueprint(weekly.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(export.bp)
    app.register_blueprint(safety.bp)

    @app.route("/manifest.webmanifest")
    def manifest():
        return send_from_directory(
            app.static_folder,
            "manifest.webmanifest",
            mimetype="application/manifest+json",
        )

    @app.route("/sw.js")
    def service_worker():
        return send_from_directory(
            app.static_folder,
            "sw.js",
            mimetype="application/javascript",
        )

    return app
