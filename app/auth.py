"""Authentication, session management, login throttling, and profile management."""

from collections import defaultdict
from functools import wraps
import re
import time

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from app.db import generate_research_id, get_db, now_utc_iso

bp = Blueprint("auth", __name__)

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,30}$")
MAX_FAILURES = 5
WINDOW_SECONDS = 15 * 60

# In-memory sliding window of failed login timestamps per lowercased username
_FAILED_LOGINS: dict[str, list[float]] = defaultdict(list)


def clear_login_throttle() -> None:
    """Reset in-memory login throttle state (used in tests)."""
    _FAILED_LOGINS.clear()


def _prune_failures(key: str, now_ts: float) -> list[float]:
    cutoff = now_ts - WINDOW_SECONDS
    recent = [t for t in _FAILED_LOGINS.get(key, []) if t > cutoff]
    if recent:
        _FAILED_LOGINS[key] = recent
    else:
        _FAILED_LOGINS.pop(key, None)
    return recent


def is_throttled(username: str) -> bool:
    """Return True if username has >= 5 failed logins in the last 15 minutes."""
    key = (username or "").strip().lower()
    if not key:
        return False
    recent = _prune_failures(key, time.monotonic())
    return len(recent) >= MAX_FAILURES


def record_failure(username: str) -> None:
    """Record a failed login timestamp for username."""
    key = (username or "").strip().lower()
    if not key:
        return
    now_ts = time.monotonic()
    _prune_failures(key, now_ts)
    _FAILED_LOGINS[key].append(now_ts)


def login_required(view):
    """Require an authenticated user, otherwise redirect to login."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped


def participant_required(view):
    """Require an authenticated participant with consent_use set."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("auth.login"))
        if g.user["role"] == "participant" and not g.user["consent_use"]:
            return redirect(url_for("consent.index"))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    """Require an authenticated admin; redirect anonymous, return 403 for participants."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("auth.login"))
        if g.user["role"] != "admin":
            abort(403)
        return view(*args, **kwargs)

    return wrapped


@bp.route("/register", methods=["GET", "POST"])
def register():
    """Register a new participant account."""
    if g.user is not None:
        return redirect(url_for("progress.home"))

    form_data = {}
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        nickname = (request.form.get("nickname") or "").strip()
        year_raw = (request.form.get("year_of_study") or "").strip()
        form_data = {
            "username": username,
            "nickname": nickname,
            "year_of_study": year_raw,
        }

        error = None
        year_val = None
        if year_raw:
            try:
                year_val = int(year_raw)
                if not (1 <= year_val <= 6):
                    error = "Year of study must be between 1 and 6."
            except ValueError:
                error = "Year of study must be a number."

        if not USERNAME_RE.match(username):
            error = "Username must be 3 to 30 letters, digits, or underscores."
        elif len(password) < 8:
            error = "Password must be at least 8 characters long."
        elif not nickname or len(nickname) > 40:
            error = "Please enter a nickname (up to 40 characters)."

        db = get_db()
        if not error:
            existing = db.execute(
                "SELECT id FROM users WHERE username = ?", (username,)
            ).fetchone()
            if existing:
                error = f"Username '{username}' is already taken. Please choose another."

        if error:
            flash(error, "error")
            return render_template("register.html", form_data=form_data, active_nav="register"), 400

        research_id = generate_research_id(db)
        cur = db.execute(
            """
            INSERT INTO users (
                username, password_hash, nickname, year_of_study, role,
                research_id, consent_use, consent_research, is_demo, created_at
            ) VALUES (?, ?, ?, ?, 'participant', ?, 0, 0, 0, ?)
            """,
            (
                username,
                generate_password_hash(password),
                nickname,
                year_val,
                research_id,
                now_utc_iso(),
            ),
        )
        db.commit()
        session.clear()
        session["user_id"] = cur.lastrowid
        return redirect(url_for("consent.index"))

    return render_template("register.html", form_data=form_data, active_nav="register")


@bp.route("/login", methods=["GET", "POST"])
def login():
    """Sign in with username and password (throttled to 5 failures / 15 min)."""
    if g.user is not None:
        return redirect(url_for("admin.dashboard") if g.user["role"] == "admin" else url_for("progress.home"))

    username = ""
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""

        if is_throttled(username):
            flash(
                "Too many failed login attempts for this username. Please wait 15 minutes before trying again.",
                "error",
            )
            return render_template("login.html", username=username, active_nav="login"), 429

        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            record_failure(username)
            flash("Invalid username or password.", "error")
            return render_template("login.html", username=username, active_nav="login"), 401

        _FAILED_LOGINS.pop(username.lower(), None)
        session.clear()
        session["user_id"] = user["id"]

        if user["role"] == "admin":
            return redirect(url_for("admin.dashboard"))
        if not user["consent_use"]:
            return redirect(url_for("consent.index"))
        return redirect(url_for("progress.home"))

    return render_template("login.html", username=username, active_nav="login")


@bp.route("/logout", methods=["POST"])
def logout():
    """Sign out and clear session."""
    session.clear()
    return redirect(url_for("progress.home"))


@bp.route("/profile", methods=["GET", "POST"])
@participant_required
def profile():
    """View and update nickname, year of study, and research opt-in."""
    if request.method == "POST":
        nickname = (request.form.get("nickname") or "").strip()
        year_raw = (request.form.get("year_of_study") or "").strip()
        consent_research = 1 if request.form.get("consent_research") == "1" else 0

        if not nickname or len(nickname) > 40:
            flash("Please provide a valid nickname (up to 40 characters).", "error")
            return render_template("profile.html", active_nav="profile"), 400

        year_val = None
        if year_raw:
            try:
                year_val = int(year_raw)
                if not (1 <= year_val <= 6):
                    raise ValueError()
            except ValueError:
                flash("Year of study must be between 1 and 6.", "error")
                return render_template("profile.html", active_nav="profile"), 400

        db = get_db()
        db.execute(
            """
            UPDATE users
            SET nickname = ?, year_of_study = ?, consent_research = ?
            WHERE id = ?
            """,
            (nickname, year_val, consent_research, g.user["id"]),
        )
        db.commit()
        flash("Your profile and privacy settings were saved.", "success")
        return redirect(url_for("auth.profile"))

    return render_template("profile.html", active_nav="profile")


@bp.route("/profile/delete", methods=["POST"])
@participant_required
def delete_account():
    """Hard-delete the participant account and all owned data after password confirmation."""
    password = request.form.get("password") or ""
    if not check_password_hash(g.user["password_hash"], password):
        flash("Password did not match. Account was not deleted.", "error")
        return redirect(url_for("auth.profile"))

    db = get_db()
    db.execute("DELETE FROM users WHERE id = ?", (g.user["id"],))
    db.commit()
    session.clear()
    flash("Your account and all associated data have been permanently deleted.", "info")
    return redirect(url_for("progress.home"))
