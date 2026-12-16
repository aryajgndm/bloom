"""Weekly check-in: confidence, exam week flag, and optional daily screen minutes."""

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app.auth import participant_required
from app.db import (
    get_db,
    now_utc_iso,
    parse_local_date,
    today_local_str,
    week_start_for,
)

bp = Blueprint("weekly", __name__)


@bp.route("/weekly", methods=["GET", "POST"])
@participant_required
def index():
    """Save or update this week's confidence, exam week flag, and optional screen minutes."""
    db = get_db()
    today_s = today_local_str()
    wk_start = week_start_for(today_s)

    if request.method == "POST":
        local_date = parse_local_date(request.form.get("local_date"))
        wk_start = week_start_for(local_date)

        try:
            confidence = int(request.form.get("confidence") or 0)
            if not (1 <= confidence <= 5):
                raise ValueError()
        except ValueError:
            flash("Please choose a confidence rating from 1 to 5.", "error")
            existing = db.execute(
                "SELECT * FROM weekly_checkins WHERE user_id = ? AND week_start = ?",
                (g.user["id"], wk_start),
            ).fetchone()
            return render_template(
                "weekly/index.html",
                week_start=wk_start,
                existing=existing,
                today_local=today_s,
                active_nav="weekly",
            ), 400

        exam_week = 1 if request.form.get("exam_week") == "1" else 0
        screen_raw = (request.form.get("screen_minutes") or "").strip()
        screen_minutes = None
        if screen_raw:
            try:
                sm = int(screen_raw)
                if not (0 <= sm <= 1440):
                    raise ValueError()
                screen_minutes = sm
            except ValueError:
                flash("Screen minutes must be between 0 and 1440.", "error")
                existing = db.execute(
                    "SELECT * FROM weekly_checkins WHERE user_id = ? AND week_start = ?",
                    (g.user["id"], wk_start),
                ).fetchone()
                return render_template(
                    "weekly/index.html",
                    week_start=wk_start,
                    existing=existing,
                    today_local=today_s,
                    active_nav="weekly",
                ), 400

        db.execute(
            """
            INSERT INTO weekly_checkins (
                user_id, week_start, confidence, exam_week, screen_minutes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, week_start) DO UPDATE SET
                confidence = excluded.confidence,
                exam_week = excluded.exam_week,
                screen_minutes = excluded.screen_minutes
            """,
            (g.user["id"], wk_start, confidence, exam_week, screen_minutes, now_utc_iso()),
        )
        db.commit()
        flash("Weekly check-in saved.", "success")
        return redirect(url_for("progress.dashboard"))

    existing = db.execute(
        "SELECT * FROM weekly_checkins WHERE user_id = ? AND week_start = ?",
        (g.user["id"], wk_start),
    ).fetchone()

    return render_template(
        "weekly/index.html",
        week_start=wk_start,
        existing=existing,
        today_local=today_s,
        active_nav="weekly",
    )
