"""Habit creation (max 5 active), daily done/missed check-ins, and archiving."""

from datetime import date, timedelta

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from app import strings
from app.auth import participant_required
from app.db import (
    get_db,
    now_utc_iso,
    parse_local_date,
    today_local_date,
    today_local_str,
    week_start_for,
)

bp = Blueprint("habits", __name__)

VALID_MISS_REASONS = {r[0] for r in strings.MISS_REASONS}
MISS_REASON_LABELS = dict(strings.MISS_REASONS)


@bp.route("/habits", methods=["GET", "POST"])
@participant_required
def index():
    """List active habits and create a new habit (max 5 active)."""
    db = get_db()

    if request.method == "POST":
        active_count = db.execute(
            "SELECT COUNT(*) FROM habits WHERE user_id = ? AND archived_at IS NULL",
            (g.user["id"],),
        ).fetchone()[0]
        if active_count >= 5:
            flash("You can have at most 5 active habits at once. Archive one first.", "error")
            return redirect(url_for("habits.index")), 400

        description = (request.form.get("description") or "").strip()
        if not description or len(description) > 120:
            flash("Habit description must be between 1 and 120 characters.", "error")
            return redirect(url_for("habits.index")), 400

        try:
            target = int(request.form.get("target_per_week") or 5)
            if not (1 <= target <= 7):
                raise ValueError()
        except ValueError:
            flash("Target frequency must be between 1 and 7 days per week.", "error")
            return redirect(url_for("habits.index")), 400

        practice_id = None
        p_raw = (request.form.get("practice_id") or "").strip()
        if p_raw:
            try:
                pid = int(p_raw)
                p_row = db.execute("SELECT id FROM practices WHERE id = ?", (pid,)).fetchone()
                if p_row:
                    practice_id = p_row["id"]
            except ValueError:
                pass

        run_id = None
        r_raw = (request.form.get("activity_run_id") or "").strip()
        if r_raw:
            try:
                rid = int(r_raw)
                r_row = db.execute(
                    "SELECT id FROM activity_runs WHERE id = ? AND user_id = ?",
                    (rid, g.user["id"]),
                ).fetchone()
                if r_row:
                    run_id = r_row["id"]
            except ValueError:
                pass

        started_on = parse_local_date(request.form.get("local_date"))
        db.execute(
            """
            INSERT INTO habits (
                user_id, description, target_per_week, practice_id, activity_run_id, started_on
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (g.user["id"], description, target, practice_id, run_id, started_on),
        )
        db.commit()
        flash("Habit added.", "success")
        return redirect(url_for("habits.index"))

    today_d = today_local_date()
    today_s = today_d.isoformat()
    wk_start = week_start_for(today_s)

    recent_dates = []
    for offset in range(4):
        d = today_d - timedelta(days=offset)
        lbl = "Today" if offset == 0 else ("Yesterday" if offset == 1 else d.strftime("%a"))
        recent_dates.append((d.isoformat(), lbl))

    raw_habits = db.execute(
        """
        SELECT h.*, p.title AS practice_title, p.slug AS practice_slug
        FROM habits h
        LEFT JOIN practices p ON p.id = h.practice_id
        WHERE h.user_id = ? AND h.archived_at IS NULL
        ORDER BY h.id DESC
        """,
        (g.user["id"],),
    ).fetchall()

    habits = []
    for h in raw_habits:
        checkins = db.execute(
            """
            SELECT local_date, status, miss_reason
            FROM habit_checkins
            WHERE habit_id = ? AND local_date >= ?
            """,
            (h["id"], (today_d - timedelta(days=6)).isoformat()),
        ).fetchall()
        by_date = {c["local_date"]: c for c in checkins}
        this_week_done = sum(
            1 for c in checkins if c["local_date"] >= wk_start and c["status"] == "done"
        )
        recent_days = []
        for ds, lbl in recent_dates:
            c = by_date.get(ds)
            recent_days.append(
                {
                    "date": ds,
                    "label": lbl,
                    "status": c["status"] if c else None,
                    "miss_reason": c["miss_reason"] if c else None,
                    "miss_reason_label": MISS_REASON_LABELS.get(c["miss_reason"], "") if c and c["miss_reason"] else "",
                }
            )
        habits.append(
            {
                "id": h["id"],
                "description": h["description"],
                "target_per_week": h["target_per_week"],
                "practice_title": h["practice_title"],
                "practice_slug": h["practice_slug"],
                "this_week_done": this_week_done,
                "recent_days": recent_days,
            }
        )

    practices = db.execute(
        "SELECT id, title FROM practices WHERE status = 'published' ORDER BY id ASC"
    ).fetchall()

    return render_template(
        "habits/index.html",
        habits=habits,
        practices=practices,
        today_local=today_s,
        active_nav="habits",
    )


@bp.route("/habits/<int:habit_id>/checkin", methods=["POST"])
@participant_required
def checkin(habit_id: int):
    """Record done or missed for today or one of the previous 3 days."""
    db = get_db()
    habit = db.execute("SELECT * FROM habits WHERE id = ?", (habit_id,)).fetchone()
    if habit is None or habit["user_id"] != g.user["id"]:
        abort(404)

    status = (request.form.get("status") or "").strip()
    if status not in ("done", "missed"):
        flash("Invalid check-in status.", "error")
        return redirect(url_for("habits.index")), 400

    local_date_str = parse_local_date(request.form.get("local_date"))
    target_date = date.fromisoformat(local_date_str)
    today_d = today_local_date()
    delta = (today_d - target_date).days
    if delta < 0 or delta > 3:
        flash("You can only check in for today or the previous 3 days.", "error")
        return redirect(url_for("habits.index")), 400

    miss_reason = (request.form.get("miss_reason") or "").strip() or None
    if status == "done":
        miss_reason = None
    elif miss_reason is not None and miss_reason not in VALID_MISS_REASONS:
        miss_reason = None

    db.execute(
        """
        INSERT INTO habit_checkins (habit_id, local_date, status, miss_reason, created_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(habit_id, local_date) DO UPDATE SET
            status = excluded.status,
            miss_reason = excluded.miss_reason,
            created_at = excluded.created_at
        """,
        (habit_id, local_date_str, status, miss_reason, now_utc_iso()),
    )
    db.commit()

    next_url = request.form.get("next")
    if next_url and next_url.startswith("/") and not next_url.startswith("//"):
        return redirect(next_url)
    return redirect(url_for("habits.index"))


@bp.route("/habits/<int:habit_id>/archive", methods=["POST"])
@participant_required
def archive(habit_id: int):
    """Archive an active habit."""
    db = get_db()
    habit = db.execute("SELECT * FROM habits WHERE id = ?", (habit_id,)).fetchone()
    if habit is None or habit["user_id"] != g.user["id"]:
        abort(404)

    db.execute(
        "UPDATE habits SET archived_at = ? WHERE id = ?", (now_utc_iso(), habit_id)
    )
    db.commit()
    flash("Habit archived.", "info")
    return redirect(url_for("habits.index"))
