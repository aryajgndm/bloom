"""De-identified CSV exports restricted to consenting, non-demo participants."""

import csv
from datetime import date
import io

from flask import Blueprint, Response, abort, render_template

from app.auth import admin_required
from app.db import get_db

bp = Blueprint("export", __name__, url_prefix="/admin/export")

EXPORT_TABLES = [
    {
        "name": "participants",
        "filename": "participants.csv",
        "columns": "research_id, cohort, year_of_study, created_date",
    },
    {
        "name": "habits",
        "filename": "habits.csv",
        "columns": "research_id, habit_id, target_per_week, started_on, practice_slug",
    },
    {
        "name": "habit_checkins",
        "filename": "habit_checkins.csv",
        "columns": "research_id, habit_id, local_date, week_index, status, miss_reason",
    },
    {
        "name": "practice_logs",
        "filename": "practice_logs.csv",
        "columns": "research_id, practice_slug, practice_type, local_date, duration_sec, helpfulness",
    },
    {
        "name": "activity_runs",
        "filename": "activity_runs.csv",
        "columns": "research_id, activity_slug, local_date, completed, outcome_id",
    },
    {
        "name": "weekly_checkins",
        "filename": "weekly_checkins.csv",
        "columns": "research_id, week_start, week_index, confidence, exam_week, screen_minutes",
    },
]


def generate_export_csv(db, table_name: str) -> str:
    """Return CSV string for one de-identified table (consent_research=1 AND is_demo=0)."""
    buf = io.StringIO()
    writer = csv.writer(buf)

    if table_name == "participants":
        writer.writerow(["research_id", "cohort", "year_of_study", "created_date"])
        rows = db.execute(
            """
            SELECT research_id, cohort, year_of_study, substr(created_at, 1, 10) AS created_date
            FROM users
            WHERE role = 'participant' AND consent_research = 1 AND is_demo = 0
            ORDER BY id ASC
            """
        ).fetchall()
        for r in rows:
            writer.writerow([r["research_id"], r["cohort"] or "", r["year_of_study"] or "", r["created_date"]])

    elif table_name == "habits":
        writer.writerow(["research_id", "habit_id", "target_per_week", "started_on", "practice_slug"])
        rows = db.execute(
            """
            SELECT u.research_id, h.id AS habit_id, h.target_per_week, h.started_on, p.slug AS practice_slug
            FROM habits h
            JOIN users u ON u.id = h.user_id
            LEFT JOIN practices p ON p.id = h.practice_id
            WHERE u.role = 'participant' AND u.consent_research = 1 AND u.is_demo = 0
            ORDER BY h.id ASC
            """
        ).fetchall()
        for r in rows:
            writer.writerow([r["research_id"], r["habit_id"], r["target_per_week"], r["started_on"], r["practice_slug"] or ""])

    elif table_name == "habit_checkins":
        writer.writerow(["research_id", "habit_id", "local_date", "week_index", "status", "miss_reason"])
        rows = db.execute(
            """
            SELECT u.research_id, h.id AS habit_id, hc.local_date, h.started_on, hc.status, hc.miss_reason
            FROM habit_checkins hc
            JOIN habits h ON h.id = hc.habit_id
            JOIN users u ON u.id = h.user_id
            WHERE u.role = 'participant' AND u.consent_research = 1 AND u.is_demo = 0
            ORDER BY hc.id ASC
            """
        ).fetchall()
        for r in rows:
            wk_idx = (date.fromisoformat(r["local_date"]) - date.fromisoformat(r["started_on"])).days // 7 + 1
            writer.writerow([r["research_id"], r["habit_id"], r["local_date"], wk_idx, r["status"], r["miss_reason"] or ""])

    elif table_name == "practice_logs":
        writer.writerow(["research_id", "practice_slug", "practice_type", "local_date", "duration_sec", "helpfulness"])
        rows = db.execute(
            """
            SELECT u.research_id, p.slug AS practice_slug, p.practice_type, l.local_date, l.duration_sec, l.helpfulness
            FROM practice_logs l
            JOIN users u ON u.id = l.user_id
            JOIN practices p ON p.id = l.practice_id
            WHERE u.role = 'participant' AND u.consent_research = 1 AND u.is_demo = 0
            ORDER BY l.id ASC
            """
        ).fetchall()
        for r in rows:
            writer.writerow([r["research_id"], r["practice_slug"], r["practice_type"], r["local_date"], r["duration_sec"], r["helpfulness"] or ""])

    elif table_name == "activity_runs":
        writer.writerow(["research_id", "activity_slug", "local_date", "completed", "outcome_id"])
        rows = db.execute(
            """
            SELECT u.research_id, a.slug AS activity_slug, r.local_date,
                   CASE WHEN r.completed_at IS NOT NULL THEN 1 ELSE 0 END AS completed,
                   r.outcome_id
            FROM activity_runs r
            JOIN users u ON u.id = r.user_id
            JOIN activities a ON a.id = r.activity_id
            WHERE u.role = 'participant' AND u.consent_research = 1 AND u.is_demo = 0
            ORDER BY r.id ASC
            """
        ).fetchall()
        for r in rows:
            writer.writerow([r["research_id"], r["activity_slug"], r["local_date"], r["completed"], r["outcome_id"] or ""])

    elif table_name == "weekly_checkins":
        writer.writerow(["research_id", "week_start", "week_index", "confidence", "exam_week", "screen_minutes"])
        rows = db.execute(
            """
            SELECT u.research_id, substr(u.created_at, 1, 10) AS created_date,
                   w.week_start, w.confidence, w.exam_week, w.screen_minutes
            FROM weekly_checkins w
            JOIN users u ON u.id = w.user_id
            WHERE u.role = 'participant' AND u.consent_research = 1 AND u.is_demo = 0
            ORDER BY w.id ASC
            """
        ).fetchall()
        for r in rows:
            wk_idx = max(1, (date.fromisoformat(r["week_start"]) - date.fromisoformat(r["created_date"])).days // 7 + 1)
            writer.writerow([
                r["research_id"],
                r["week_start"],
                wk_idx,
                r["confidence"],
                r["exam_week"],
                "" if r["screen_minutes"] is None else r["screen_minutes"],
            ])
    else:
        raise KeyError(table_name)

    return buf.getvalue()


@bp.route("")
@bp.route("/")
@admin_required
def index():
    return render_template(
        "admin/export.html",
        export_tables=EXPORT_TABLES,
        active_nav="admin_export",
    )


@bp.route("/<table_name>.csv")
@admin_required
def download_csv(table_name: str):
    valid = {t["name"] for t in EXPORT_TABLES}
    if table_name not in valid:
        abort(404)
    db = get_db()
    csv_text = generate_export_csv(db, table_name)
    return Response(
        csv_text,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={table_name}.csv"},
    )
