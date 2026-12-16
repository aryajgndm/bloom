"""SQLite connection management, schema initialization, and date helpers."""

from datetime import date, datetime, timedelta, timezone
import os
import secrets
import sqlite3
from zoneinfo import ZoneInfo

from flask import current_app, g
from werkzeug.security import generate_password_hash

DEFAULT_TZ = ZoneInfo("Asia/Kolkata")


def now_utc_iso() -> str:
    """Return current UTC timestamp in ISO 8601 format."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def today_local_date() -> date:
    """Return today's date in the default Asia/Kolkata timezone."""
    return datetime.now(DEFAULT_TZ).date()


def today_local_str() -> str:
    """Return today's YYYY-MM-DD string in the default timezone."""
    return today_local_date().isoformat()


def parse_local_date(raw: str | None) -> str:
    """Validate and return YYYY-MM-DD local date, defaulting to Asia/Kolkata today."""
    if raw:
        try:
            return date.fromisoformat(raw.strip()).isoformat()
        except ValueError:
            pass
    return today_local_str()


def week_start_for(date_str: str) -> str:
    """Return Monday YYYY-MM-DD for the week containing date_str."""
    d = date.fromisoformat(date_str)
    monday = d - timedelta(days=d.weekday())
    return monday.isoformat()


def get_db() -> sqlite3.Connection:
    """Open or reuse a per-request SQLite connection with foreign keys enabled."""
    if "db" not in g:
        db_path = current_app.config["DATABASE"]
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        g.db = conn
    return g.db


def close_db(e=None) -> None:
    """Close request-scoped SQLite connection."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def generate_research_id(db: sqlite3.Connection) -> str:
    """Generate a unique 8-character alphanumeric research_id."""
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    for _ in range(50):
        candidate = "".join(secrets.choice(alphabet) for _ in range(8))
        exists = db.execute(
            "SELECT 1 FROM users WHERE research_id = ?", (candidate,)
        ).fetchone()
        if not exists:
            return candidate
    raise RuntimeError("Could not generate unique research_id")


def init_db(db_path: str | None = None, reset: bool = True) -> None:
    """Create database tables from schema.sql and bootstrap the initial admin."""
    target = db_path or current_app.config["DATABASE"]
    os.makedirs(os.path.dirname(target), exist_ok=True)
    if reset and os.path.exists(target):
        os.remove(target)

    schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
    with open(schema_path, "r", encoding="utf-8") as f:
        schema_sql = f.read()

    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(schema_sql)

    admin_user = os.environ.get("ADMIN_USERNAME", "admin")
    admin_pass = os.environ.get("ADMIN_PASSWORD", "InspireAdmin2026!")
    existing = conn.execute(
        "SELECT id FROM users WHERE username = ?", (admin_user,)
    ).fetchone()
    if not existing:
        conn.execute(
            """
            INSERT INTO users (
                username, password_hash, nickname, role, research_id,
                consent_use, consent_research, consent_at, is_demo, created_at
            ) VALUES (?, ?, ?, 'admin', ?, 1, 0, ?, 0, ?)
            """,
            (
                admin_user,
                generate_password_hash(admin_pass),
                "Admin",
                generate_research_id(conn),
                now_utc_iso(),
                now_utc_iso(),
            ),
        )
    conn.commit()
    conn.close()
