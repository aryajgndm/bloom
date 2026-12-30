"""Admin console: aggregate counts, content builder, preview, and participant management."""

import json
import re
import secrets

from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import generate_password_hash

from app.auth import admin_required
from app.content import (
    ContentValidationError,
    check_activity_publishable,
    score_activity,
    validate_activity_definition,
    validate_practice_definition,
)
from app.db import get_db, now_utc_iso, today_local_str
from app.safety import contains_distress

bp = Blueprint("admin", __name__, url_prefix="/admin")

SLUG_RE = re.compile(r"^[a-z0-9-]+$")

DEFAULT_ACTIVITY_DEF = {
    "version": 1,
    "steps": [
        {"id": "intro", "type": "info", "body": "Welcome to this activity."},
    ],
    "outcomes": [
        {
            "id": "default_outcome",
            "default": True,
            "title": "Reflection complete",
            "summary": "Thank you for taking a moment to reflect.",
            "next_step": "Try one small practice today.",
            "practices": [],
            "habit_suggestion": "",
        }
    ],
}

DEFAULT_PRACTICE_DEF = {
    "version": 1,
    "intro": "Take a quiet moment to settle in.",
    "closing": "Notice how you feel right now.",
    "pattern": {"inhale": 4, "hold_in": 0, "exhale": 6, "hold_out": 0, "rounds": 6},
}


@bp.route("")
@bp.route("/")
@admin_required
def dashboard():
    """Aggregate counts only — never exposes participant reflection answers or responses."""
    db = get_db()
    stats = {
        "participants": db.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'participant'"
        ).fetchone()[0],
        "completed_runs": db.execute(
            "SELECT COUNT(*) FROM activity_runs WHERE completed_at IS NOT NULL"
        ).fetchone()[0],
        "practice_logs_total": db.execute(
            "SELECT COUNT(*) FROM practice_logs"
        ).fetchone()[0],
    }

    weekly_counts = db.execute(
        """
        SELECT strftime('%Y-W%W', local_date) AS week_label, COUNT(*) AS log_count
        FROM practice_logs
        GROUP BY week_label
        ORDER BY week_label DESC
        LIMIT 12
        """
    ).fetchall()

    return render_template(
        "admin/dashboard.html",
        stats=stats,
        weekly_counts=weekly_counts,
        active_nav="admin",
    )


def _resolve_topic_id(db, topic_id_raw: str, new_topic_name: str):
    name = (new_topic_name or "").strip()
    if name:
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "topic"
        existing = db.execute("SELECT id FROM topics WHERE slug = ?", (slug,)).fetchone()
        if existing:
            return existing["id"]
        cur = db.execute("INSERT INTO topics (slug, name) VALUES (?, ?)", (slug, name))
        return cur.lastrowid
    try:
        return int(topic_id_raw) if topic_id_raw else None
    except ValueError:
        return None


@bp.route("/activities")
@admin_required
def activities_list():
    db = get_db()
    activities = db.execute(
        """
        SELECT a.*, t.name AS topic_name
        FROM activities a
        LEFT JOIN topics t ON t.id = a.topic_id
        ORDER BY a.id DESC
        """
    ).fetchall()
    return render_template(
        "admin/activities_list.html",
        activities=activities,
        active_nav="admin_activities",
    )


@bp.route("/activities/new", methods=["GET", "POST"])
@admin_required
def activity_new():
    return _activity_form(None)


@bp.route("/activities/<int:activity_id>/edit", methods=["GET", "POST"])
@admin_required
def activity_edit(activity_id: int):
    db = get_db()
    activity = db.execute("SELECT * FROM activities WHERE id = ?", (activity_id,)).fetchone()
    if activity is None:
        abort(404)
    return _activity_form(activity)


def _activity_form(activity):
    db = get_db()
    topics = db.execute("SELECT * FROM topics ORDER BY id ASC").fetchall()
    published_practices = [
        {"slug": r["slug"], "title": r["title"]}
        for r in db.execute(
            "SELECT slug, title FROM practices WHERE status = 'published' ORDER BY id ASC"
        ).fetchall()
    ]

    if request.method == "POST":
        title = (request.form.get("title") or "").strip()
        slug = (request.form.get("slug") or "").strip()
        summary = (request.form.get("summary") or "").strip()
        activity_type = (request.form.get("activity_type") or "scenario").strip()
        est_minutes = request.form.get("est_minutes", type=int) or 5
        def_raw = request.form.get("definition_json") or "{}"

        form_state = {
            "title": title,
            "slug": slug,
            "summary": summary,
            "topic_id": request.form.get("topic_id") or "",
            "activity_type": activity_type,
            "est_minutes": est_minutes,
        }

        error = None
        if not title or len(title) > 120:
            error = "Field 'title' is required and must be at most 120 characters."
        elif not SLUG_RE.match(slug):
            error = "Field 'slug' must contain only lowercase letters, numbers, and hyphens."
        elif not summary or len(summary) > 600:
            error = "Field 'summary' is required and must be at most 600 characters."
        elif activity_type not in ("game", "scenario", "experiment", "quiz"):
            error = "Invalid 'activity_type'."

        if not error:
            try:
                defn = json.loads(def_raw)
                validate_activity_definition(defn)
            except json.JSONDecodeError as exc:
                error = f"Definition JSON syntax error: {exc}"
            except ContentValidationError as exc:
                error = str(exc)

        if not error:
            dup = db.execute(
                "SELECT id FROM activities WHERE slug = ? AND id != ?",
                (slug, activity["id"] if activity else -1),
            ).fetchone()
            if dup:
                error = f"Slug '{slug}' is already in use."

        if error:
            flash(error, "error")
            return render_template(
                "admin/activity_form.html",
                activity=activity,
                form=form_state,
                topics=topics,
                published_practices=published_practices,
                definition_json=def_raw,
                active_nav="admin_activities",
            ), 400

        topic_id = _resolve_topic_id(
            db, request.form.get("topic_id") or "", request.form.get("new_topic_name") or ""
        )
        normalized_json = json.dumps(defn)
        if activity is None:
            cur = db.execute(
                """
                INSERT INTO activities (
                    slug, title, summary, topic_id, activity_type,
                    est_minutes, definition, status, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'draft', ?)
                """,
                (
                    slug,
                    title,
                    summary,
                    topic_id,
                    activity_type,
                    est_minutes,
                    normalized_json,
                    now_utc_iso(),
                ),
            )
            db.commit()
            flash("Activity created as draft.", "success")
            return redirect(url_for("admin.activity_edit", activity_id=cur.lastrowid))
        else:
            db.execute(
                """
                UPDATE activities
                SET slug = ?, title = ?, summary = ?, topic_id = ?, activity_type = ?,
                    est_minutes = ?, definition = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    slug,
                    title,
                    summary,
                    topic_id,
                    activity_type,
                    est_minutes,
                    normalized_json,
                    now_utc_iso(),
                    activity["id"],
                ),
            )
            db.commit()
            flash("Activity saved.", "success")
            return redirect(url_for("admin.activity_edit", activity_id=activity["id"]))

    if activity:
        form_state = {
            "title": activity["title"],
            "slug": activity["slug"],
            "summary": activity["summary"],
            "topic_id": activity["topic_id"],
            "activity_type": activity["activity_type"],
            "est_minutes": activity["est_minutes"],
        }
        definition_json = activity["definition"]
    else:
        form_state = {
            "title": "",
            "slug": "",
            "summary": "",
            "topic_id": topics[0]["id"] if topics else "",
            "activity_type": "scenario",
            "est_minutes": 5,
        }
        definition_json = json.dumps(DEFAULT_ACTIVITY_DEF, indent=2)

    return render_template(
        "admin/activity_form.html",
        activity=activity,
        form=form_state,
        topics=topics,
        published_practices=published_practices,
        definition_json=definition_json,
        active_nav="admin_activities",
    )


@bp.route("/activities/<int:activity_id>/publish", methods=["POST"])
@admin_required
def activity_publish(activity_id: int):
    db = get_db()
    act = db.execute("SELECT * FROM activities WHERE id = ?", (activity_id,)).fetchone()
    if act is None:
        abort(404)
    defn = json.loads(act["definition"])
    err_msg = None
    try:
        validate_activity_definition(defn)
    except ContentValidationError as exc:
        err_msg = str(exc)

    if not err_msg:
        missing = check_activity_publishable(db, defn)
        if missing:
            err_msg = (
                f"Cannot publish '{act['title']}': missing or unpublished practice slug(s): "
                f"{', '.join(missing)}."
            )

    if err_msg:
        flash(err_msg, "error")
        activities = db.execute(
            """
            SELECT a.*, t.name AS topic_name
            FROM activities a
            LEFT JOIN topics t ON t.id = a.topic_id
            ORDER BY a.id DESC
            """
        ).fetchall()
        return render_template(
            "admin/activities_list.html",
            activities=activities,
            active_nav="admin_activities",
        ), 400

    db.execute(
        "UPDATE activities SET status = 'published', updated_at = ? WHERE id = ?",
        (now_utc_iso(), activity_id),
    )
    db.commit()
    flash(f"Published '{act['title']}'.", "success")
    return redirect(url_for("admin.activities_list"))


@bp.route("/activities/<int:activity_id>/unpublish", methods=["POST"])
@admin_required
def activity_unpublish(activity_id: int):
    db = get_db()
    act = db.execute("SELECT * FROM activities WHERE id = ?", (activity_id,)).fetchone()
    if act is None:
        abort(404)
    db.execute(
        "UPDATE activities SET status = 'draft', updated_at = ? WHERE id = ?",
        (now_utc_iso(), activity_id),
    )
    db.commit()
    flash(f"Unpublished '{act['title']}'.", "info")
    return redirect(url_for("admin.activities_list"))


@bp.route("/activities/<int:activity_id>/duplicate", methods=["POST"])
@admin_required
def activity_duplicate(activity_id: int):
    db = get_db()
    act = db.execute("SELECT * FROM activities WHERE id = ?", (activity_id,)).fetchone()
    if act is None:
        abort(404)
    base_slug = f"{act['slug']}-copy"
    new_slug = base_slug
    counter = 2
    while db.execute("SELECT 1 FROM activities WHERE slug = ?", (new_slug,)).fetchone():
        new_slug = f"{base_slug}-{counter}"
        counter += 1

    cur = db.execute(
        """
        INSERT INTO activities (
            slug, title, summary, topic_id, activity_type,
            est_minutes, definition, status, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 'draft', ?)
        """,
        (
            new_slug,
            f"{act['title']} (Copy)",
            act["summary"],
            act["topic_id"],
            act["activity_type"],
            act["est_minutes"],
            act["definition"],
            now_utc_iso(),
        ),
    )
    db.commit()
    flash("Activity duplicated as draft.", "success")
    return redirect(url_for("admin.activity_edit", activity_id=cur.lastrowid))


@bp.route("/activities/<int:activity_id>/preview", methods=["GET", "POST"])
@admin_required
def activity_preview(activity_id: int):
    """Run an activity in admin preview mode without persisting anything to DB."""
    db = get_db()
    act = db.execute("SELECT * FROM activities WHERE id = ?", (activity_id,)).fetchone()
    if act is None:
        abort(404)
    defn = json.loads(act["definition"])
    steps = defn.get("steps", [])
    step_num = request.args.get("step", default=0, type=int)

    preview_key = f"admin_preview_{activity_id}"
    answers = session.get(preview_key, [])

    if step_num < 0 or step_num >= len(steps):
        outcome = score_activity(defn, answers)
        practice_slugs = outcome.get("practices", [])
        recommended_practices = []
        if practice_slugs:
            placeholders = ",".join("?" for _ in practice_slugs)
            rows = db.execute(
                f"SELECT * FROM practices WHERE slug IN ({placeholders}) AND status = 'published'",
                practice_slugs,
            ).fetchall()
            by_slug = {r["slug"]: r for r in rows}
            recommended_practices = [by_slug[s] for s in practice_slugs if s in by_slug]
        session.pop(preview_key, None)
        return render_template(
            "discover/result.html",
            run_id=0,
            activity=act,
            outcome=outcome,
            recommended_practices=recommended_practices,
            today_local=today_local_str(),
            is_preview=True,
            active_nav="admin_activities",
        )

    step_obj = steps[step_num]
    saved_map = {a.get("step_id"): a for a in answers}
    saved_answer = saved_map.get(step_obj["id"], {})

    if request.method == "POST":
        stype = step_obj.get("type")
        free_texts = []

        if stype == "quiz":
            if request.form.get("advance") == "1":
                return redirect(url_for("admin.activity_preview", activity_id=activity_id, step=step_num + 1))
            chosen_id = (request.form.get("value") or "").strip()
            valid_opt = next((o for o in step_obj.get("options", []) if o["id"] == chosen_id), None)
            if valid_opt is None:
                flash("Please choose an answer.", "error")
                return redirect(url_for("admin.activity_preview", activity_id=activity_id, step=step_num))
            entry = {"step_id": step_obj["id"], "value": chosen_id}
            answers = [a for a in answers if a.get("step_id") != step_obj["id"]]
            answers.append(entry)
            session[preview_key] = answers
            return render_template(
                "discover/step.html",
                run_id=0,
                activity_id=activity_id,
                activity_title=act["title"],
                step=step_obj,
                step_num=step_num,
                total_steps=len(steps),
                saved_answer=entry,
                display_options=step_obj.get("options", []),
                quiz_feedback={"is_correct": bool(valid_opt.get("correct")), "chosen": chosen_id},
                is_preview=True,
                active_nav="admin_activities",
            )

        if stype == "choice":
            chosen = (request.form.get("value") or "").strip()
            valid_ids = {o["id"] for o in step_obj.get("options", [])}
            if chosen not in valid_ids:
                flash("Please pick one option to continue.", "error")
                return redirect(url_for("admin.activity_preview", activity_id=activity_id, step=step_num))
            reflections = {}
            for r in step_obj.get("reflect", []):
                txt = (request.form.get(f"reflect_{r['id']}") or "").strip()[:500]
                if txt:
                    reflections[r["id"]] = txt
                    free_texts.append(txt)
            entry = {"step_id": step_obj["id"], "value": chosen, "reflections": reflections}
        elif stype == "reflect":
            txt = (request.form.get("value") or "").strip()[:500]
            if txt:
                free_texts.append(txt)
            entry = {"step_id": step_obj["id"], "value": txt}
        elif stype == "scale":
            val_raw = (request.form.get("value") or "").strip()
            try:
                val_int = int(val_raw)
                if not (1 <= val_int <= 5):
                    raise ValueError()
            except ValueError:
                flash("Please pick a number from 1 to 5.", "error")
                return redirect(url_for("admin.activity_preview", activity_id=activity_id, step=step_num))
            entry = {"step_id": step_obj["id"], "value": val_int}
        else:
            entry = {"step_id": step_obj["id"], "value": "seen"}

        answers = [a for a in answers if a.get("step_id") != step_obj["id"]]
        answers.append(entry)
        session[preview_key] = answers
        if contains_distress(free_texts):
            flash("Distress phrase matched (preview mode).", "info")
        return redirect(url_for("admin.activity_preview", activity_id=activity_id, step=step_num + 1))

    return render_template(
        "discover/step.html",
        run_id=0,
        activity_id=activity_id,
        activity_title=act["title"],
        step=step_obj,
        step_num=step_num,
        total_steps=len(steps),
        saved_answer=saved_answer,
        display_options=step_obj.get("options", []),
        quiz_feedback=None,
        is_preview=True,
        active_nav="admin_activities",
    )


@bp.route("/practices")
@admin_required
def practices_list():
    db = get_db()
    practices = db.execute(
        """
        SELECT p.*, t.name AS topic_name
        FROM practices p
        LEFT JOIN topics t ON t.id = p.topic_id
        ORDER BY p.id DESC
        """
    ).fetchall()
    return render_template(
        "admin/practices_list.html",
        practices=practices,
        active_nav="admin_practices",
    )


@bp.route("/practices/new", methods=["GET", "POST"])
@admin_required
def practice_new():
    return _practice_form(None)


@bp.route("/practices/<int:practice_id>/edit", methods=["GET", "POST"])
@admin_required
def practice_edit(practice_id: int):
    db = get_db()
    practice = db.execute("SELECT * FROM practices WHERE id = ?", (practice_id,)).fetchone()
    if practice is None:
        abort(404)
    return _practice_form(practice)


def _practice_form(practice):
    db = get_db()
    topics = db.execute("SELECT * FROM topics ORDER BY id ASC").fetchall()

    if request.method == "POST":
        title = (request.form.get("title") or "").strip()
        slug = (request.form.get("slug") or "").strip()
        summary = (request.form.get("summary") or "").strip()
        practice_type = (request.form.get("practice_type") or "breathing").strip()
        est_minutes = request.form.get("est_minutes", type=int) or 3
        def_raw = request.form.get("definition_json") or "{}"

        form_state = {
            "title": title,
            "slug": slug,
            "summary": summary,
            "topic_id": request.form.get("topic_id") or "",
            "practice_type": practice_type,
            "est_minutes": est_minutes,
        }

        error = None
        if not title or len(title) > 120:
            error = "Field 'title' is required (max 120 characters)."
        elif not SLUG_RE.match(slug):
            error = "Field 'slug' must contain only lowercase letters, digits, and hyphens."
        elif not summary or len(summary) > 600:
            error = "Field 'summary' is required (max 600 characters)."

        if not error:
            try:
                defn = json.loads(def_raw)
                validate_practice_definition(practice_type, defn)
            except json.JSONDecodeError as exc:
                error = f"Definition JSON syntax error: {exc}"
            except ContentValidationError as exc:
                error = str(exc)

        if not error:
            dup = db.execute(
                "SELECT id FROM practices WHERE slug = ? AND id != ?",
                (slug, practice["id"] if practice else -1),
            ).fetchone()
            if dup:
                error = f"Slug '{slug}' is already in use."

        if error:
            flash(error, "error")
            return render_template(
                "admin/practice_form.html",
                practice=practice,
                form=form_state,
                topics=topics,
                definition_json=def_raw,
                active_nav="admin_practices",
            ), 400

        topic_id = _resolve_topic_id(db, request.form.get("topic_id") or "", "")
        normalized = json.dumps(defn)
        if practice is None:
            cur = db.execute(
                """
                INSERT INTO practices (
                    slug, title, summary, topic_id, practice_type,
                    est_minutes, definition, status, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'draft', ?)
                """,
                (
                    slug,
                    title,
                    summary,
                    topic_id,
                    practice_type,
                    est_minutes,
                    normalized,
                    now_utc_iso(),
                ),
            )
            db.commit()
            flash("Practice created as draft.", "success")
            return redirect(url_for("admin.practice_edit", practice_id=cur.lastrowid))
        else:
            db.execute(
                """
                UPDATE practices
                SET slug = ?, title = ?, summary = ?, topic_id = ?, practice_type = ?,
                    est_minutes = ?, definition = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    slug,
                    title,
                    summary,
                    topic_id,
                    practice_type,
                    est_minutes,
                    normalized,
                    now_utc_iso(),
                    practice["id"],
                ),
            )
            db.commit()
            flash("Practice saved.", "success")
            return redirect(url_for("admin.practice_edit", practice_id=practice["id"]))

    if practice:
        form_state = {
            "title": practice["title"],
            "slug": practice["slug"],
            "summary": practice["summary"],
            "topic_id": practice["topic_id"],
            "practice_type": practice["practice_type"],
            "est_minutes": practice["est_minutes"],
        }
        definition_json = practice["definition"]
    else:
        form_state = {
            "title": "",
            "slug": "",
            "summary": "",
            "topic_id": topics[0]["id"] if topics else "",
            "practice_type": "breathing",
            "est_minutes": 3,
        }
        definition_json = json.dumps(DEFAULT_PRACTICE_DEF, indent=2)

    return render_template(
        "admin/practice_form.html",
        practice=practice,
        form=form_state,
        topics=topics,
        definition_json=definition_json,
        active_nav="admin_practices",
    )


@bp.route("/practices/<int:practice_id>/publish", methods=["POST"])
@admin_required
def practice_publish(practice_id: int):
    db = get_db()
    p = db.execute("SELECT * FROM practices WHERE id = ?", (practice_id,)).fetchone()
    if p is None:
        abort(404)
    db.execute(
        "UPDATE practices SET status = 'published', updated_at = ? WHERE id = ?",
        (now_utc_iso(), practice_id),
    )
    db.commit()
    flash(f"Published '{p['title']}'.", "success")
    return redirect(url_for("admin.practices_list"))


@bp.route("/practices/<int:practice_id>/unpublish", methods=["POST"])
@admin_required
def practice_unpublish(practice_id: int):
    db = get_db()
    p = db.execute("SELECT * FROM practices WHERE id = ?", (practice_id,)).fetchone()
    if p is None:
        abort(404)
    db.execute(
        "UPDATE practices SET status = 'draft', updated_at = ? WHERE id = ?",
        (now_utc_iso(), practice_id),
    )
    db.commit()
    flash(f"Unpublished '{p['title']}'.", "info")
    return redirect(url_for("admin.practices_list"))


@bp.route("/practices/<int:practice_id>/duplicate", methods=["POST"])
@admin_required
def practice_duplicate(practice_id: int):
    db = get_db()
    p = db.execute("SELECT * FROM practices WHERE id = ?", (practice_id,)).fetchone()
    if p is None:
        abort(404)
    base_slug = f"{p['slug']}-copy"
    new_slug = base_slug
    counter = 2
    while db.execute("SELECT 1 FROM practices WHERE slug = ?", (new_slug,)).fetchone():
        new_slug = f"{base_slug}-{counter}"
        counter += 1
    cur = db.execute(
        """
        INSERT INTO practices (
            slug, title, summary, topic_id, practice_type,
            est_minutes, definition, status, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 'draft', ?)
        """,
        (
            new_slug,
            f"{p['title']} (Copy)",
            p["summary"],
            p["topic_id"],
            p["practice_type"],
            p["est_minutes"],
            p["definition"],
            now_utc_iso(),
        ),
    )
    db.commit()
    flash("Practice duplicated as draft.", "success")
    return redirect(url_for("admin.practice_edit", practice_id=cur.lastrowid))


@bp.route("/participants")
@admin_required
def participants():
    """List participants with cohort and last activity date (never reflection text)."""
    db = get_db()
    rows = db.execute(
        """
        SELECT
            u.id, u.nickname, u.username, u.cohort, u.is_demo, u.created_at,
            MAX(
                COALESCE(
                    (SELECT MAX(local_date) FROM activity_runs ar WHERE ar.user_id = u.id), ''
                ),
                COALESCE(
                    (SELECT MAX(local_date) FROM practice_logs pl WHERE pl.user_id = u.id), ''
                ),
                COALESCE(
                    (SELECT MAX(hc.local_date) FROM habit_checkins hc JOIN habits h ON h.id = hc.habit_id WHERE h.user_id = u.id), ''
                )
            ) AS last_activity
        FROM users u
        WHERE u.role = 'participant'
        ORDER BY u.id DESC
        """
    ).fetchall()

    temp_pw = session.pop("admin_temp_password", None)
    return render_template(
        "admin/participants.html",
        participants=rows,
        temp_password_info=temp_pw,
        active_nav="admin_participants",
    )


@bp.route("/participants/<int:user_id>/cohort", methods=["POST"])
@admin_required
def set_cohort(user_id: int):
    db = get_db()
    u = db.execute(
        "SELECT id FROM users WHERE id = ? AND role = 'participant'", (user_id,)
    ).fetchone()
    if u is None:
        abort(404)
    cohort = (request.form.get("cohort") or "").strip()[:40] or None
    db.execute("UPDATE users SET cohort = ? WHERE id = ?", (cohort, user_id))
    db.commit()
    flash("Cohort updated.", "success")
    return redirect(url_for("admin.participants"))


@bp.route("/participants/<int:user_id>/reset-password", methods=["POST"])
@admin_required
def reset_password(user_id: int):
    db = get_db()
    u = db.execute(
        "SELECT id, username FROM users WHERE id = ? AND role = 'participant'", (user_id,)
    ).fetchone()
    if u is None:
        abort(404)
    temp_password = secrets.token_urlsafe(9)
    db.execute(
        "UPDATE users SET password_hash = ? WHERE id = ?",
        (generate_password_hash(temp_password), user_id),
    )
    db.commit()
    session["admin_temp_password"] = {"username": u["username"], "password": temp_password}
    return redirect(url_for("admin.participants"))
