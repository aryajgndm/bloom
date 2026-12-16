"""CLI helper for InspireMinds: init-db, seed, seed-demo, export, run."""

import argparse
from datetime import timedelta
import json
import os
import secrets
import sys

from werkzeug.security import generate_password_hash

from app import create_app
from app.content import load_seed_directory
from app.db import generate_research_id, get_db, init_db, now_utc_iso, today_local_date, week_start_for
from app.export import EXPORT_TABLES, generate_export_csv


def cmd_init_db(app) -> None:
    init_db(app.config["DATABASE"], reset=True)
    print(f"Initialized database at {app.config['DATABASE']}")


def cmd_seed(app) -> None:
    root_dir = os.path.dirname(os.path.abspath(__file__))
    seed_dir = os.path.join(root_dir, "seed")
    with app.app_context():
        db = get_db()
        counts = load_seed_directory(db, seed_dir)
    print(f"Seeded {counts['topics']} topics, {counts['practices']} practices, {counts['activities']} activities.")


def seed_demo_account(db, password: str | None = None) -> str:
    """Create or reset demo_student with 8 weeks of synthetic data (is_demo=1)."""
    pw = password or secrets.token_urlsafe(10)
    existing = db.execute("SELECT id FROM users WHERE username = 'demo_student'").fetchone()
    if existing:
        db.execute("DELETE FROM users WHERE id = ?", (existing["id"],))

    today_d = today_local_date()
    # Align started_on to the Monday 7 weeks before this Monday so W1..W7 are completed weeks and W8 is current
    started_d = today_d - timedelta(days=today_d.weekday() + 49)
    started_s = started_d.isoformat()

    cur = db.execute(
        """
        INSERT INTO users (
            username, password_hash, nickname, year_of_study, role, cohort,
            research_id, consent_use, consent_research, consent_at, is_demo, created_at
        ) VALUES ('demo_student', ?, 'Alex', 2, 'participant', 'demo', ?, 1, 0, ?, 1, ?)
        """,
        (generate_password_hash(pw), generate_research_id(db), now_utc_iso(), started_s + "T09:00:00+00:00"),
    )
    uid = cur.lastrowid

    practice_rows = {
        r["slug"]: r for r in db.execute("SELECT id, slug FROM practices").fetchall()
    }
    act_row = db.execute("SELECT id, definition FROM activities WHERE slug = 'night-before-exam'").fetchone()
    if act_row:
        sample_answers = json.dumps([
            {"step_id": "setup", "value": "seen"},
            {
                "step_id": "first_move",
                "value": "scroll",
                "reflections": {
                    "why_choice": "I felt overwhelmed by the syllabus and wanted quick relief.",
                    "unobserved": "Probably yes, it feels automatic late at night.",
                    "next_time": "Take two slow breaths before touching my phone.",
                },
            },
            {"step_id": "late_info", "value": "seen"},
            {
                "step_id": "reply",
                "value": "be_honest",
                "reflections": {
                    "feeling_before": "Anxious about falling behind my classmates.",
                    "tell_friend": "You know more than you think — focus on one topic at a time.",
                },
            },
            {"step_id": "fear_level", "value": 4},
            {"step_id": "what_helps", "value": "Two minutes of breathing helps; doom-scrolling makes it worse."},
        ])
        db.execute(
            """
            INSERT INTO activity_runs (
                user_id, activity_id, definition_snapshot, answers, current_step,
                outcome_id, started_at, completed_at, local_date
            ) VALUES (?, ?, ?, ?, 5, 'avoidance_pattern', ?, ?, ?)
            """,
            (
                uid,
                act_row["id"],
                act_row["definition"],
                sample_answers,
                started_s + "T10:00:00+00:00",
                started_s + "T10:08:00+00:00",
                started_s,
            ),
        )

    breath_id = practice_rows["calming-breath"]["id"] if "calming-breath" in practice_rows else None
    hab_cur = db.execute(
        """
        INSERT INTO habits (user_id, description, target_per_week, practice_id, started_on)
        VALUES (?, 'Two minutes of calming breath before each study block', 5, ?, ?)
        """,
        (uid, breath_id, started_s),
    )
    hid = hab_cur.lastrowid

    # Weekly done counts out of target 5:
    # W1-W3: 4, 5, 4 (~87%); W4: 4 (80%); W5-W6 (exam weeks): 2, 3 (40%-60%); W7-W8: 4, 4 (80% recovery)
    weekly_done_counts = [4, 5, 4, 4, 2, 3, 4, 4]
    exam_week_indices = {5, 6}
    seen_week_starts = set()

    for w_idx, done_target in enumerate(weekly_done_counts, start=1):
        w_start_d = started_d + timedelta(days=(w_idx - 1) * 7)
        # Habit check-ins across the 7 days of this week (up to today)
        for day_off in range(7):
            cd = w_start_d + timedelta(days=day_off)
            if cd > today_d:
                continue
            status = "done" if day_off < done_target else "missed"
            miss_reason = None if status == "done" else ("exams" if w_idx in exam_week_indices else "no_time")
            db.execute(
                """
                INSERT INTO habit_checkins (habit_id, local_date, status, miss_reason, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (hid, cd.isoformat(), status, miss_reason, cd.isoformat() + "T20:00:00+00:00"),
            )

        # Weekly check-in covering this week's Monday
        mon_s = week_start_for(w_start_d.isoformat())
        if mon_s not in seen_week_starts:
            seen_week_starts.add(mon_s)
            is_exam = 1 if w_idx in exam_week_indices else 0
            conf = 2 if is_exam else (4 if w_idx >= 7 else 3)
            db.execute(
                """
                INSERT INTO weekly_checkins (user_id, week_start, confidence, exam_week, screen_minutes, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id, week_start) DO UPDATE SET exam_week = MAX(exam_week, excluded.exam_week)
                """,
                (uid, mon_s, conf, is_exam, 195 if is_exam else 160, mon_s + "T18:00:00+00:00"),
            )

        # Matching practice logs (including recent 4 weeks + this week)
        if breath_id:
            for p_day in (0, 2, 4):
                pd = w_start_d + timedelta(days=p_day)
                if pd <= today_d:
                    db.execute(
                        """
                        INSERT INTO practice_logs (user_id, practice_id, logged_at, local_date, duration_sec, helpfulness)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (uid, breath_id, pd.isoformat() + "T17:00:00+00:00", pd.isoformat(), 150, 4 if w_idx >= 7 else 3),
                    )

    if "evening-journal" in practice_rows:
        j_date = (today_d - timedelta(days=2)).isoformat()
        db.execute(
            """
            INSERT INTO practice_logs (user_id, practice_id, logged_at, local_date, duration_sec, helpfulness, responses)
            VALUES (?, ?, ?, ?, 300, 5, ?)
            """,
            (
                uid,
                practice_rows["evening-journal"]["id"],
                j_date + "T21:30:00+00:00",
                j_date,
                json.dumps({
                    "went_well": "Finished two study blocks without checking social feeds.",
                    "hard": "Starting the toughest chapter after dinner.",
                    "tomorrow": "Put my phone in my bag before opening my notes.",
                }),
            ),
        )

    db.commit()
    return pw


def cmd_seed_demo(app) -> None:
    with app.app_context():
        db = get_db()
        pw = seed_demo_account(db)
    print(f"Created demo account 'demo_student' with password (shown once): {pw}")


def cmd_export(app, out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    with app.app_context():
        db = get_db()
        for tbl in EXPORT_TABLES:
            csv_text = generate_export_csv(db, tbl["name"])
            out_path = os.path.join(out_dir, tbl["filename"])
            with open(out_path, "w", encoding="utf-8", newline="") as f:
                f.write(csv_text)
            print(f"Wrote {out_path}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="InspireMinds management CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init-db", help="Initialize database schema and initial admin")
    sub.add_parser("seed", help="Load seed topics, practices, and activities")
    sub.add_parser("seed-demo", help="Create demo_student with 8 weeks of synthetic data")
    exp = sub.add_parser("export", help="Export de-identified CSV files")
    exp.add_argument("--out", default="exports", help="Output directory for CSV files")
    run_p = sub.add_parser("run", help="Run the development server")
    run_p.add_argument("--port", type=int, default=int(os.environ.get("PORT", 5000)), help="Port to listen on")

    args = parser.parse_args(argv)
    app = create_app()
    if args.command == "init-db":
        cmd_init_db(app)
    elif args.command == "seed":
        cmd_seed(app)
    elif args.command == "seed-demo":
        cmd_seed_demo(app)
    elif args.command == "export":
        cmd_export(app, args.out)
    elif args.command == "run":
        app.run(host="127.0.0.1", port=args.port, debug=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
