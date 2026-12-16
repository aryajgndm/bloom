"""Informed consent flow required before accessing participant routes."""

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app.auth import login_required
from app.db import get_db, now_utc_iso

bp = Blueprint("consent", __name__)


@bp.route("/consent", methods=["GET", "POST"])
@login_required
def index():
    """Display terms of use and optional research opt-in (unchecked by default)."""
    if g.user["role"] == "admin":
        return redirect(url_for("admin.dashboard"))

    if request.method == "POST":
        consent_use = request.form.get("consent_use") == "1"
        consent_research = 1 if request.form.get("consent_research") == "1" else 0
        if not consent_use:
            flash("Please confirm that you understand and agree to use InspireMinds.", "error")
            return render_template("consent.html", active_nav=""), 400

        db = get_db()
        db.execute(
            """
            UPDATE users
            SET consent_use = 1, consent_research = ?, consent_at = ?
            WHERE id = ?
            """,
            (consent_research, now_utc_iso(), g.user["id"]),
        )
        db.commit()
        return redirect(url_for("progress.home"))

    return render_template("consent.html", active_nav="")
