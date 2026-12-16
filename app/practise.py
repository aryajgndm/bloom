"""Part 2: Practices list, interactive player, and logging."""

import json

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from app.auth import participant_required
from app.db import get_db, now_utc_iso, parse_local_date, today_local_str
from app.safety import contains_distress, render_support_screen

bp = Blueprint("practise", __name__)


@bp.route("/practise")
@participant_required
def index():
    """List all published practices."""
    db = get_db()
    practices = db.execute(
        "SELECT * FROM practices WHERE status = 'published' ORDER BY id ASC"
    ).fetchall()
    return render_template("practise/index.html", practices=practices, active_nav="practise")


@bp.route("/practise/<slug>")
@participant_required
def run(slug: str):
    """Run a published practice (404 if draft or missing)."""
    db = get_db()
    practice = db.execute(
        "SELECT * FROM practices WHERE slug = ? AND status = 'published'", (slug,)
    ).fetchone()
    if practice is None:
        abort(404)

    definition = json.loads(practice["definition"])
    return render_template(
        "practise/player.html",
        practice=practice,
        definition=definition,
        definition_json=definition,
        today_local=today_local_str(),
        active_nav="practise",
    )


@bp.route("/practise/<slug>/log", methods=["POST"])
@participant_required
def log_practice(slug: str):
    """Save practice duration, optional 1-5 helpfulness rating, and private responses."""
    db = get_db()
    practice = db.execute(
        "SELECT * FROM practices WHERE slug = ? AND status = 'published'", (slug,)
    ).fetchone()
    if practice is None:
        abort(404)

    definition = json.loads(practice["definition"])
    local_date = parse_local_date(request.form.get("local_date"))

    try:
        duration_sec = max(1, min(7200, int(request.form.get("duration_sec") or (practice["est_minutes"] * 60))))
    except ValueError:
        duration_sec = practice["est_minutes"] * 60

    helpfulness = None
    help_raw = (request.form.get("helpfulness") or "").strip()
    if help_raw:
        try:
            h_val = int(help_raw)
            if 1 <= h_val <= 5:
                helpfulness = h_val
        except ValueError:
            pass

    responses = {}
    free_texts = []
    if practice["practice_type"] in ("release", "journal", "regulation"):
        for step in definition.get("steps", []):
            key = f"resp_{step['id']}"
            raw_val = (request.form.get(key) or "").strip()[:500]
            if step["input"] == "text" and raw_val:
                responses[step["id"]] = raw_val
                free_texts.append(raw_val)
            elif step["input"] == "scale" and raw_val:
                try:
                    s_val = int(raw_val)
                    if 1 <= s_val <= 5:
                        responses[step["id"]] = s_val
                except ValueError:
                    pass

    note = (request.form.get("note") or "").strip()[:500]
    if note:
        responses["note"] = note
        free_texts.append(note)

    db.execute(
        """
        INSERT INTO practice_logs (
            user_id, practice_id, logged_at, local_date,
            duration_sec, helpfulness, responses
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            g.user["id"],
            practice["id"],
            now_utc_iso(),
            local_date,
            duration_sec,
            helpfulness,
            json.dumps(responses) if responses else None,
        ),
    )
    db.commit()

    if contains_distress(free_texts):
        return render_support_screen(url_for("progress.home"))

    flash(f"Logged '{practice['title']}'. Well done!", "success")
    return redirect(url_for("progress.home"))
