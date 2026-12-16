"""Part 1: Awareness activities, step player, reflections, and deterministic outcomes."""

import json
import random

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

from app.auth import participant_required
from app.content import score_activity
from app.db import get_db, now_utc_iso, parse_local_date, today_local_str
from app.safety import contains_distress, render_support_screen

bp = Blueprint("discover", __name__)


@bp.route("/discover")
@participant_required
def index():
    """List published activities grouped by topic."""
    db = get_db()
    topics = db.execute("SELECT id, slug, name FROM topics ORDER BY id ASC").fetchall()
    activities = db.execute(
        """
        SELECT a.*, o.id AS open_run_id
        FROM activities a
        LEFT JOIN activity_runs o
          ON o.activity_id = a.id AND o.user_id = ? AND o.completed_at IS NULL
        WHERE a.status = 'published'
        ORDER BY a.id ASC
        """,
        (g.user["id"],),
    ).fetchall()

    grouped = []
    for t in topics:
        t_acts = [a for a in activities if a["topic_id"] == t["id"]]
        if t_acts:
            grouped.append({"topic": t, "activities": t_acts})

    untagged = [a for a in activities if a["topic_id"] is None]
    if untagged:
        grouped.append({"topic": {"slug": "general", "name": "General"}, "activities": untagged})

    return render_template("discover/index.html", grouped_topics=grouped, active_nav="discover")


@bp.route("/discover/<slug>")
@participant_required
def detail(slug: str):
    """Show activity intro with Start or Resume button (404 if draft)."""
    db = get_db()
    activity = db.execute(
        "SELECT * FROM activities WHERE slug = ? AND status = 'published'", (slug,)
    ).fetchone()
    if activity is None:
        abort(404)

    topic = None
    if activity["topic_id"]:
        topic = db.execute("SELECT * FROM topics WHERE id = ?", (activity["topic_id"],)).fetchone()

    open_run = db.execute(
        """
        SELECT * FROM activity_runs
        WHERE user_id = ? AND activity_id = ? AND completed_at IS NULL
        ORDER BY id DESC LIMIT 1
        """,
        (g.user["id"], activity["id"]),
    ).fetchone()

    return render_template(
        "discover/intro.html",
        activity=activity,
        topic=topic,
        open_run=open_run,
        today_local=today_local_str(),
        active_nav="discover",
    )


@bp.route("/discover/<slug>/start", methods=["POST"])
@participant_required
def start(slug: str):
    """Create a run with a definition snapshot and redirect to step 0."""
    db = get_db()
    activity = db.execute(
        "SELECT * FROM activities WHERE slug = ? AND status = 'published'", (slug,)
    ).fetchone()
    if activity is None:
        abort(404)

    if request.form.get("fresh") != "1":
        open_run = db.execute(
            """
            SELECT id, current_step FROM activity_runs
            WHERE user_id = ? AND activity_id = ? AND completed_at IS NULL
            ORDER BY id DESC LIMIT 1
            """,
            (g.user["id"], activity["id"]),
        ).fetchone()
        if open_run is not None:
            return redirect(
                url_for("discover.step", run_id=open_run["id"], step_num=open_run["current_step"])
            )

    local_date = parse_local_date(request.form.get("local_date"))
    cur = db.execute(
        """
        INSERT INTO activity_runs (
            user_id, activity_id, definition_snapshot, answers,
            current_step, started_at, local_date
        ) VALUES (?, ?, ?, '[]', 0, ?, ?)
        """,
        (g.user["id"], activity["id"], activity["definition"], now_utc_iso(), local_date),
    )
    db.commit()
    return redirect(url_for("discover.step", run_id=cur.lastrowid, step_num=0))


@bp.route("/runs/<int:run_id>/step/<int:step_num>", methods=["GET", "POST"])
@participant_required
def step(run_id: int, step_num: int):
    """Show an activity step from the run's snapshot, save answers, and advance."""
    db = get_db()
    run = db.execute("SELECT * FROM activity_runs WHERE id = ?", (run_id,)).fetchone()
    if run is None or run["user_id"] != g.user["id"]:
        abort(404)

    activity = db.execute(
        "SELECT title FROM activities WHERE id = ?", (run["activity_id"],)
    ).fetchone()
    defn = json.loads(run["definition_snapshot"])
    steps = defn.get("steps", [])

    if step_num < 0 or step_num >= len(steps):
        if run["completed_at"]:
            return redirect(url_for("discover.result", run_id=run_id))
        abort(404)

    current_step_obj = steps[step_num]
    answers = json.loads(run["answers"] or "[]")
    saved_map = {a["step_id"]: a for a in answers}
    saved_answer = saved_map.get(current_step_obj["id"], {})

    if request.method == "POST":
        stype = current_step_obj["type"]
        free_texts = []
        quiz_feedback = None

        if stype == "quiz":
            if request.form.get("advance") == "1":
                next_idx = step_num + 1
                return _advance_run(db, run, defn, answers, next_idx)

            chosen_id = (request.form.get("value") or "").strip()
            valid_opt = next(
                (o for o in current_step_obj["options"] if o["id"] == chosen_id), None
            )
            if valid_opt is None:
                flash("Please choose an answer.", "error")
                return redirect(url_for("discover.step", run_id=run_id, step_num=step_num))

            entry = {"step_id": current_step_obj["id"], "value": chosen_id}
            _upsert_answer(answers, entry)
            db.execute(
                "UPDATE activity_runs SET answers = ?, current_step = ? WHERE id = ?",
                (json.dumps(answers), step_num, run_id),
            )
            db.commit()
            quiz_feedback = {"is_correct": bool(valid_opt.get("correct")), "chosen": chosen_id}
            return render_template(
                "discover/step.html",
                run_id=run_id,
                activity_title=activity["title"] if activity else "Activity",
                step=current_step_obj,
                step_num=step_num,
                total_steps=len(steps),
                saved_answer=entry,
                display_options=current_step_obj["options"],
                quiz_feedback=quiz_feedback,
                is_preview=False,
                active_nav="discover",
            )

        elif stype == "info":
            _upsert_answer(answers, {"step_id": current_step_obj["id"], "value": "seen"})

        elif stype == "choice":
            chosen = (request.form.get("value") or "").strip()
            valid_ids = {o["id"] for o in current_step_obj["options"]}
            if chosen not in valid_ids:
                flash("Please pick one option to continue.", "error")
                return redirect(url_for("discover.step", run_id=run_id, step_num=step_num))
            reflections = {}
            for r in current_step_obj.get("reflect", []):
                txt = (request.form.get(f"reflect_{r['id']}") or "").strip()[:500]
                if txt:
                    reflections[r["id"]] = txt
                    free_texts.append(txt)
            _upsert_answer(
                answers,
                {
                    "step_id": current_step_obj["id"],
                    "value": chosen,
                    "reflections": reflections,
                },
            )

        elif stype == "reflect":
            txt = (request.form.get("value") or "").strip()[:500]
            if txt:
                free_texts.append(txt)
            _upsert_answer(answers, {"step_id": current_step_obj["id"], "value": txt})

        elif stype == "scale":
            val_raw = (request.form.get("value") or "").strip()
            try:
                val_int = int(val_raw)
                if not (1 <= val_int <= 5):
                    raise ValueError()
            except ValueError:
                flash("Please pick a number from 1 to 5.", "error")
                return redirect(url_for("discover.step", run_id=run_id, step_num=step_num))
            _upsert_answer(answers, {"step_id": current_step_obj["id"], "value": val_int})

        next_idx = step_num + 1
        resp = _advance_run(db, run, defn, answers, next_idx, commit_only=True)
        if contains_distress(free_texts):
            return render_support_screen(resp)
        return redirect(resp)

    display_options = list(current_step_obj.get("options", []))
    if current_step_obj["type"] == "quiz":
        seed_key = f"quiz_order_{run_id}_{step_num}"
        if seed_key not in session:
            ids = [o["id"] for o in display_options]
            random.shuffle(ids)
            session[seed_key] = ids
        order_map = {oid: i for i, oid in enumerate(session[seed_key])}
        display_options.sort(key=lambda o: order_map.get(o["id"], 999))

    return render_template(
        "discover/step.html",
        run_id=run_id,
        activity_title=activity["title"] if activity else "Activity",
        step=current_step_obj,
        step_num=step_num,
        total_steps=len(steps),
        saved_answer=saved_answer,
        display_options=display_options,
        quiz_feedback=None,
        is_preview=False,
        active_nav="discover",
    )


def _upsert_answer(answers: list[dict], entry: dict) -> None:
    for idx, existing in enumerate(answers):
        if existing.get("step_id") == entry["step_id"]:
            answers[idx] = entry
            return
    answers.append(entry)


def _advance_run(db, run, defn: dict, answers: list[dict], next_idx: int, commit_only: bool = False):
    steps = defn.get("steps", [])
    if next_idx >= len(steps):
        outcome = score_activity(defn, answers)
        db.execute(
            """
            UPDATE activity_runs
            SET answers = ?, current_step = ?, outcome_id = ?, completed_at = ?
            WHERE id = ?
            """,
            (json.dumps(answers), len(steps) - 1, outcome["id"], now_utc_iso(), run["id"]),
        )
        db.commit()
        target = url_for("discover.result", run_id=run["id"])
    else:
        db.execute(
            "UPDATE activity_runs SET answers = ?, current_step = ? WHERE id = ?",
            (json.dumps(answers), next_idx, run["id"]),
        )
        db.commit()
        target = url_for("discover.step", run_id=run["id"], step_num=next_idx)

    return target if commit_only else redirect(target)


@bp.route("/runs/<int:run_id>/result")
@participant_required
def result(run_id: int):
    """Render activity outcome, recommended practices, and prefilled habit form."""
    db = get_db()
    run = db.execute("SELECT * FROM activity_runs WHERE id = ?", (run_id,)).fetchone()
    if run is None or run["user_id"] != g.user["id"]:
        abort(404)

    activity = db.execute("SELECT * FROM activities WHERE id = ?", (run["activity_id"],)).fetchone()
    defn = json.loads(run["definition_snapshot"])
    answers = json.loads(run["answers"] or "[]")
    outcome = None
    if run["outcome_id"]:
        outcome = next((o for o in defn.get("outcomes", []) if o["id"] == run["outcome_id"]), None)
    if outcome is None:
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

    return render_template(
        "discover/result.html",
        run_id=run_id,
        activity=activity,
        outcome=outcome,
        recommended_practices=recommended_practices,
        today_local=today_local_str(),
        is_preview=False,
        active_nav="discover",
    )
