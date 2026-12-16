"""Home, landing, about, and Progress dashboard (Section 17 calculations)."""

from datetime import date, datetime, timedelta
import json

from flask import Blueprint, g, redirect, render_template, request, url_for

from app.auth import participant_required
from app.db import (
    DEFAULT_TZ,
    get_db,
    today_local_date,
    today_local_str,
    week_start_for,
)
from app.safety import get_helpline_text

bp = Blueprint("progress", __name__)


def _time_greeting() -> str:
    hour = datetime.now(DEFAULT_TZ).hour
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


@bp.route("/", endpoint="home")
def landing():
    """Public landing page, or Home for signed-in participants."""
    if g.user is not None:
        if g.user["role"] == "admin":
            return redirect(url_for("admin.dashboard"))
        if not g.user["consent_use"]:
            return redirect(url_for("consent.index"))
        return home()
    return render_template("landing.html", active_nav="")


@participant_required
def home():
    """Participant Home: greeting, pending today habits, suggested activity/practice, peer stub."""
    db = get_db()
    today_s = today_local_str()
    wk_start = week_start_for(today_s)

    active_habits = db.execute(
        "SELECT * FROM habits WHERE user_id = ? AND archived_at IS NULL ORDER BY id DESC",
        (g.user["id"],),
    ).fetchall()

    checked_today_ids = {
        r["habit_id"]
        for r in db.execute(
            """
            SELECT hc.habit_id
            FROM habit_checkins hc
            JOIN habits h ON h.id = hc.habit_id
            WHERE h.user_id = ? AND hc.local_date = ?
            """,
            (g.user["id"], today_s),
        ).fetchall()
    }
    pending_habits = [h for h in active_habits if h["id"] not in checked_today_ids]

    open_run = db.execute(
        """
        SELECT a.*
        FROM activity_runs r
        JOIN activities a ON a.id = r.activity_id
        WHERE r.user_id = ? AND r.completed_at IS NULL AND a.status = 'published'
        ORDER BY r.id DESC LIMIT 1
        """,
        (g.user["id"],),
    ).fetchone()

    has_open_run = open_run is not None
    suggested_activity = open_run
    if suggested_activity is None:
        suggested_activity = db.execute(
            """
            SELECT * FROM activities
            WHERE status = 'published'
              AND id NOT IN (
                SELECT activity_id FROM activity_runs WHERE user_id = ? AND completed_at IS NOT NULL
              )
            ORDER BY id ASC LIMIT 1
            """,
            (g.user["id"],),
        ).fetchone()
    if suggested_activity is None:
        suggested_activity = db.execute(
            "SELECT * FROM activities WHERE status = 'published' ORDER BY id ASC LIMIT 1"
        ).fetchone()

    suggested_practice = db.execute(
        """
        SELECT p.*
        FROM habits h
        JOIN practices p ON p.id = h.practice_id
        WHERE h.user_id = ? AND h.archived_at IS NULL AND p.status = 'published'
        ORDER BY h.id DESC LIMIT 1
        """,
        (g.user["id"],),
    ).fetchone()
    if suggested_practice is None:
        suggested_practice = db.execute(
            "SELECT * FROM practices WHERE status = 'published' ORDER BY id ASC LIMIT 1"
        ).fetchone()

    weekly_done = (
        db.execute(
            "SELECT 1 FROM weekly_checkins WHERE user_id = ? AND week_start = ?",
            (g.user["id"], wk_start),
        ).fetchone()
        is not None
    )

    return render_template(
        "home.html",
        greeting=_time_greeting(),
        pending_habits=pending_habits,
        active_habits_count=len(active_habits),
        suggested_activity=suggested_activity,
        has_open_run=has_open_run,
        suggested_practice=suggested_practice,
        weekly_done=weekly_done,
        today_local=today_s,
        active_nav="home",
    )


@bp.route("/about")
def about():
    """Public About, disclaimer, helpline, and privacy summary."""
    return render_template(
        "about.html",
        helpline_text=get_helpline_text(),
        active_nav="about",
    )


def compute_habit_metrics(db, user_id: int, habit, today_d: date) -> dict:
    """Compute weekly rates, completed-week consistency, weeks on target, and 8-week chart."""
    started_d = date.fromisoformat(habit["started_on"])
    target = int(habit["target_per_week"])
    current_week_idx = max(1, (today_d - started_d).days // 7 + 1)

    checkins = db.execute(
        "SELECT local_date, status FROM habit_checkins WHERE habit_id = ?",
        (habit["id"],),
    ).fetchall()

    done_by_week: dict[int, int] = {}
    for c in checkins:
        if c["status"] == "done":
            cd = date.fromisoformat(c["local_date"])
            w_idx = (cd - started_d).days // 7 + 1
            if w_idx >= 1:
                done_by_week[w_idx] = done_by_week.get(w_idx, 0) + 1

    exam_week_starts = {
        r["week_start"]
        for r in db.execute(
            "SELECT week_start FROM weekly_checkins WHERE user_id = ? AND exam_week = 1",
            (user_id,),
        ).fetchall()
    }

    def _is_exam_habit_week(w_idx: int) -> bool:
        w_start = started_d + timedelta(days=(w_idx - 1) * 7)
        for offset in range(7):
            day_s = (w_start + timedelta(days=offset)).isoformat()
            if week_start_for(day_s) in exam_week_starts:
                return True
        return False

    completed_weeks_count = current_week_idx - 1
    completed_rates = []
    for w_idx in range(1, current_week_idx):
        done_n = done_by_week.get(w_idx, 0)
        completed_rates.append(min(done_n, target) / target)

    consistency_pct = (
        round((sum(completed_rates) / len(completed_rates)) * 100)
        if completed_rates
        else None
    )

    cur_done = done_by_week.get(current_week_idx, 0)
    current_week_rate_pct = round((min(cur_done, target) / target) * 100)

    weeks_on_target = 0
    for r in reversed(completed_rates):
        if r >= 1.0:
            weeks_on_target += 1
        else:
            break

    start_idx = 1 if current_week_idx <= 8 else current_week_idx - 7
    chart_weeks = []
    for w_idx in range(start_idx, start_idx + 8):
        done_n = done_by_week.get(w_idx, 0)
        rate = min(done_n, target) / target if w_idx <= current_week_idx else 0.0
        chart_weeks.append(
            {
                "week_index": w_idx,
                "done_count": done_n,
                "target": target,
                "rate": rate,
                "is_exam_week": _is_exam_habit_week(w_idx) if w_idx <= current_week_idx else False,
            }
        )

    return {
        "consistency_pct": consistency_pct,
        "current_week_rate_pct": current_week_rate_pct,
        "weeks_on_target": weeks_on_target,
        "completed_weeks_count": completed_weeks_count,
        "chart_weeks": chart_weeks,
    }


@bp.route("/progress")
@participant_required
def dashboard():
    """Participant Progress dashboard following Section 17 exactly."""
    db = get_db()
    today_d = today_local_date()
    today_s = today_d.isoformat()
    wk_start = week_start_for(today_s)
    wk_end = (date.fromisoformat(wk_start) + timedelta(days=6)).isoformat()

    # 1. Practice days this week out of 7
    p_dates = {
        r["local_date"]
        for r in db.execute(
            "SELECT local_date FROM practice_logs WHERE user_id = ? AND local_date BETWEEN ? AND ?",
            (g.user["id"], wk_start, wk_end),
        ).fetchall()
    }
    h_dates = {
        r["local_date"]
        for r in db.execute(
            """
            SELECT hc.local_date
            FROM habit_checkins hc
            JOIN habits h ON h.id = hc.habit_id
            WHERE h.user_id = ? AND hc.status = 'done' AND hc.local_date BETWEEN ? AND ?
            """,
            (g.user["id"], wk_start, wk_end),
        ).fetchall()
    }
    practice_days_week = len(p_dates | h_dates)

    # Minutes practised this week
    sec_week = db.execute(
        """
        SELECT COALESCE(SUM(duration_sec), 0)
        FROM practice_logs
        WHERE user_id = ? AND local_date BETWEEN ? AND ?
        """,
        (g.user["id"], wk_start, wk_end),
    ).fetchone()[0]
    minutes_this_week = round(sec_week / 60)

    # 2. Habits & 8-week chart (defaulting to newest habit)
    habits = db.execute(
        "SELECT * FROM habits WHERE user_id = ? AND archived_at IS NULL ORDER BY id DESC",
        (g.user["id"],),
    ).fetchall()
    if not habits:
        habits = db.execute(
            "SELECT * FROM habits WHERE user_id = ? ORDER BY id DESC",
            (g.user["id"],),
        ).fetchall()

    selected_habit = None
    req_habit_id = request.args.get("habit_id", type=int)
    if req_habit_id:
        selected_habit = next((h for h in habits if h["id"] == req_habit_id), None)
    if selected_habit is None and habits:
        selected_habit = habits[0]

    habit_consistency_pct = None
    current_week_rate_pct = None
    weeks_on_target = 0
    chart_weeks = []
    if selected_habit is not None:
        metrics = compute_habit_metrics(db, g.user["id"], selected_habit, today_d)
        habit_consistency_pct = metrics["consistency_pct"]
        current_week_rate_pct = metrics["current_week_rate_pct"]
        weeks_on_target = metrics["weeks_on_target"]
        chart_weeks = metrics["chart_weeks"]

    # 3. Practice minutes by type for the last 4 weeks
    four_weeks_ago = (today_d - timedelta(days=27)).isoformat()
    min_rows = db.execute(
        """
        SELECT p.practice_type, COUNT(l.id) AS sessions, COALESCE(SUM(l.duration_sec), 0) AS total_sec
        FROM practice_logs l
        JOIN practices p ON p.id = l.practice_id
        WHERE l.user_id = ? AND l.local_date >= ?
        GROUP BY p.practice_type
        ORDER BY total_sec DESC
        """,
        (g.user["id"], four_weeks_ago),
    ).fetchall()
    minutes_by_type = [
        {
            "practice_type": r["practice_type"],
            "sessions": r["sessions"],
            "minutes": round(r["total_sec"] / 60),
        }
        for r in min_rows
    ]

    # Helpfulness trend (recent 6 rated logs)
    help_rows = db.execute(
        """
        SELECT l.local_date AS date, p.title, l.helpfulness
        FROM practice_logs l
        JOIN practices p ON p.id = l.practice_id
        WHERE l.user_id = ? AND l.helpfulness IS NOT NULL
        ORDER BY l.local_date DESC, l.id DESC
        LIMIT 6
        """,
        (g.user["id"],),
    ).fetchall()

    # 4. Private reflection history, newest first, searchable (?q=)
    search_q = (request.args.get("q") or "").strip()
    reflections = _collect_private_reflections(db, g.user["id"], search_q)

    return render_template(
        "progress/dashboard.html",
        practice_days_week=practice_days_week,
        habit_consistency_pct=habit_consistency_pct,
        current_week_rate_pct=current_week_rate_pct,
        weeks_on_target=weeks_on_target,
        minutes_this_week=minutes_this_week,
        habits=habits,
        selected_habit=selected_habit,
        chart_weeks=chart_weeks,
        minutes_by_type=minutes_by_type,
        helpfulness_trend=help_rows,
        reflections=reflections,
        search_q=search_q,
        active_nav="progress",
    )


def _collect_private_reflections(db, user_id: int, search_q: str) -> list[dict]:
    items = []

    runs = db.execute(
        """
        SELECT r.id, r.local_date, r.started_at, r.definition_snapshot, r.answers, a.title
        FROM activity_runs r
        JOIN activities a ON a.id = r.activity_id
        WHERE r.user_id = ?
        """,
        (user_id,),
    ).fetchall()

    for r in runs:
        defn = json.loads(r["definition_snapshot"])
        steps_by_id = {s["id"]: s for s in defn.get("steps", [])}
        for ans in json.loads(r["answers"] or "[]"):
            st = steps_by_id.get(ans.get("step_id"))
            if not st:
                continue
            if st["type"] == "reflect" and ans.get("value"):
                items.append(
                    {
                        "sort_key": (r["local_date"], r["started_at"], r["id"]),
                        "date": r["local_date"],
                        "source_title": r["title"],
                        "prompt": st["prompt"],
                        "answer": ans["value"],
                    }
                )
            elif st["type"] == "choice" and ans.get("reflections"):
                r_prompts = {rp["id"]: rp["prompt"] for rp in st.get("reflect", [])}
                for rid, rval in ans["reflections"].items():
                    if rval:
                        items.append(
                            {
                                "sort_key": (r["local_date"], r["started_at"], r["id"]),
                                "date": r["local_date"],
                                "source_title": r["title"],
                                "prompt": r_prompts.get(rid, "Reflection"),
                                "answer": rval,
                            }
                        )

    logs = db.execute(
        """
        SELECT l.id, l.local_date, l.logged_at, l.responses, p.title, p.definition
        FROM practice_logs l
        JOIN practices p ON p.id = l.practice_id
        WHERE l.user_id = ? AND l.responses IS NOT NULL
        """,
        (user_id,),
    ).fetchall()

    for l in logs:
        resps = json.loads(l["responses"] or "{}")
        pdef = json.loads(l["definition"])
        prompts_by_id = {s["id"]: s.get("prompt", s["id"]) for s in pdef.get("steps", []) if "id" in s}
        for k, v in resps.items():
            if isinstance(v, str) and v.strip():
                prompt_lbl = "Personal note" if k == "note" else prompts_by_id.get(k, k)
                items.append(
                    {
                        "sort_key": (l["local_date"], l["logged_at"], l["id"]),
                        "date": l["local_date"],
                        "source_title": l["title"],
                        "prompt": prompt_lbl,
                        "answer": v,
                    }
                )

    items.sort(key=lambda x: x["sort_key"], reverse=True)
    if search_q:
        ql = search_q.lower()
        items = [
            it
            for it in items
            if ql in it["source_title"].lower()
            or ql in it["prompt"].lower()
            or ql in it["answer"].lower()
        ]
    return items
