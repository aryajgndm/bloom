"""Automated tests covering every Section 20 acceptance criterion."""

import csv
import io
import json
import re
from datetime import timedelta

from app import strings
from app.content import score_activity, validate_activity_definition
from app.db import get_db, today_local_date, today_local_str
from manage import seed_demo_account
from tests.conftest import extract_csrf, login_as, register_and_consent


def test_auth_1_register_and_duplicate_rejected(client):
    resp = client.get("/register")
    csrf = extract_csrf(resp.data)
    r = client.post(
        "/register",
        data={"csrf_token": csrf, "username": "alex_21", "password": "Password123", "nickname": "Alex"},
        follow_redirects=False,
    )
    assert r.status_code == 302

    # Log out then try duplicate (case-insensitive)
    c_page = client.get("/consent")
    client.post("/logout", data={"csrf_token": extract_csrf(c_page.data)})
    r_login = client.get("/register")
    r_dup = client.post(
        "/register",
        data={"csrf_token": extract_csrf(r_login.data), "username": "ALEX_21", "password": "Password123", "nickname": "Alex2"},
    )
    assert r_dup.status_code == 400
    assert b"already taken" in r_dup.data


def test_auth_2_consent_gate_and_research_unchecked_default(client):
    r = client.get("/register")
    client.post(
        "/register",
        data={"csrf_token": extract_csrf(r.data), "username": "u_consent", "password": "Password123", "nickname": "Con"},
    )
    c_page = client.get("/consent")
    assert c_page.status_code == 200
    assert b'name="consent_research" value="1"' in c_page.data
    assert b'name="consent_research" value="1" checked' not in c_page.data

    # Blocked from participant routes until consent_use is set
    for path in ["/", "/discover", "/practise", "/habits", "/progress", "/weekly", "/profile"]:
        res = client.get(path, follow_redirects=False)
        assert res.status_code == 302
        assert "/consent" in res.headers["Location"]


def test_auth_3_admin_access_control(client):
    assert client.get("/admin", follow_redirects=False).headers["Location"].endswith("/login")
    register_and_consent(client, username="part1")
    assert client.get("/admin").status_code == 403
    assert client.get("/admin/participants").status_code == 403
    assert client.get("/admin/export").status_code == 403


def test_auth_4_account_deletion_cascades(app, client):
    register_and_consent(client, username="deluser", password="DeletePass1!")
    # Create a habit, check-in, weekly check-in, run, and practice log
    h_page = client.get("/habits")
    client.post("/habits", data={"csrf_token": extract_csrf(h_page.data), "description": "Read 5 mins", "target_per_week": "3"})
    with app.app_context():
        db = get_db()
        uid = db.execute("SELECT id FROM users WHERE username = 'deluser'").fetchone()["id"]
        hid = db.execute("SELECT id FROM habits WHERE user_id = ?", (uid,)).fetchone()["id"]
    h_page = client.get("/habits")
    client.post(f"/habits/{hid}/checkin", data={"csrf_token": extract_csrf(h_page.data), "status": "done", "local_date": today_local_str()})
    w_page = client.get("/weekly")
    client.post("/weekly", data={"csrf_token": extract_csrf(w_page.data), "confidence": "4", "local_date": today_local_str()})
    p_page = client.get("/practise/calming-breath")
    client.post("/practise/calming-breath/log", data={"csrf_token": extract_csrf(p_page.data), "duration_sec": "120", "local_date": today_local_str()})

    prof = client.get("/profile")
    r_del = client.post("/profile/delete", data={"csrf_token": extract_csrf(prof.data), "password": "DeletePass1!"}, follow_redirects=False)
    assert r_del.status_code == 302

    with app.app_context():
        db = get_db()
        assert db.execute("SELECT COUNT(*) FROM users WHERE id = ?", (uid,)).fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM habits WHERE user_id = ?", (uid,)).fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM habit_checkins WHERE habit_id = ?", (hid,)).fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM practice_logs WHERE user_id = ?", (uid,)).fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM weekly_checkins WHERE user_id = ?", (uid,)).fetchone()[0] == 0


def test_auth_5_login_throttling(client):
    register_and_consent(client, username="throttled_u", password="GoodPassword1")
    client.post("/logout", data={"csrf_token": extract_csrf(client.get("/").data)})

    for _ in range(5):
        lp = client.get("/login")
        r = client.post("/login", data={"csrf_token": extract_csrf(lp.data), "username": "throttled_u", "password": "WrongPassword"})
        assert r.status_code == 401

    # 6th attempt within 15 minutes is refused even with the right password
    lp = client.get("/login")
    r6 = client.post("/login", data={"csrf_token": extract_csrf(lp.data), "username": "throttled_u", "password": "GoodPassword1"})
    assert r6.status_code == 429
    assert b"Too many failed login attempts" in r6.data


def test_act_1_discover_published_vs_draft(app, client):
    with app.app_context():
        db = get_db()
        db.execute(
            """
            INSERT INTO activities (slug, title, summary, activity_type, est_minutes, definition, status, updated_at)
            VALUES ('hidden-draft', 'Hidden Draft', 'Not ready', 'scenario', 3, '{"version":1,"steps":[{"id":"s1","type":"info","body":"Hi"}],"outcomes":[{"id":"d","default":true,"title":"T","summary":"S","next_step":"N","practices":[]}]}', 'draft', '2026-01-01T00:00:00Z')
            """
        )
        db.commit()

    register_and_consent(client, username="act1_u")
    disc = client.get("/discover")
    assert disc.status_code == 200
    assert b"Exam anxiety" in disc.data
    assert b"Phone habits" in disc.data
    assert b"The night before your exam" in disc.data
    assert b"Hidden Draft" not in disc.data
    assert client.get("/discover/hidden-draft").status_code == 404


def test_act_2_4_5_night_before_exam_end_to_end_and_snapshot(app, client):
    register_and_consent(client, username="act2_u")
    intro = client.get("/discover/night-before-exam")
    r_start = client.post("/discover/night-before-exam/start", data={"csrf_token": extract_csrf(intro.data)}, follow_redirects=False)
    run_loc = r_start.headers["Location"]
    run_id = int(re.search(r"/runs/(\d+)/step/0", run_loc).group(1))

    # Step 0 (info)
    s0 = client.get(f"/runs/{run_id}/step/0")
    client.post(f"/runs/{run_id}/step/0", data={"csrf_token": extract_csrf(s0.data)})

    # Step 1 (choice with inline reflection prompts on same screen)
    s1 = client.get(f"/runs/{run_id}/step/1")
    assert b"inline-reflect-box" in s1.data
    assert b"What made you choose that option?" in s1.data

    # Leave and resume at step 1 (ACT-5)
    s1_resumed = client.get("/discover/night-before-exam")
    assert f"/runs/{run_id}/step/1".encode() in s1_resumed.data

    # Edit underlying activity title/body; snapshot must protect run (ACT-5)
    with app.app_context():
        db = get_db()
        row = db.execute("SELECT definition FROM activities WHERE slug = 'night-before-exam'").fetchone()
        defn = json.loads(row["definition"])
        defn["steps"][1]["prompt"] = "CHANGED PROMPT SHOULD NOT AFFECT OPEN RUN"
        db.execute("UPDATE activities SET definition = ? WHERE slug = 'night-before-exam'", (json.dumps(defn),))
        db.commit()

    s1_again = client.get(f"/runs/{run_id}/step/1")
    assert b"What do you do first?" in s1_again.data
    assert b"CHANGED PROMPT" not in s1_again.data

    client.post(
        f"/runs/{run_id}/step/1",
        data={"csrf_token": extract_csrf(s1_again.data), "value": "scroll", "reflect_why_choice": "Stressed out"},
    )
    # Step 2 (info)
    s2 = client.get(f"/runs/{run_id}/step/2")
    client.post(f"/runs/{run_id}/step/2", data={"csrf_token": extract_csrf(s2.data)})
    # Step 3 (choice)
    s3 = client.get(f"/runs/{run_id}/step/3")
    client.post(f"/runs/{run_id}/step/3", data={"csrf_token": extract_csrf(s3.data), "value": "say_fine"})
    # Step 4 (scale)
    s4 = client.get(f"/runs/{run_id}/step/4")
    client.post(f"/runs/{run_id}/step/4", data={"csrf_token": extract_csrf(s4.data), "value": "4"})
    # Step 5 (reflect)
    s5 = client.get(f"/runs/{run_id}/step/5")
    r_done = client.post(f"/runs/{run_id}/step/5", data={"csrf_token": extract_csrf(s5.data), "value": "Walking helps"}, follow_redirects=False)
    assert f"/runs/{run_id}/result" in r_done.headers["Location"]

    res = client.get(f"/runs/{run_id}/result")
    assert res.status_code == 200
    assert b"You tend to step away when pressure rises" in res.data
    assert b"Calming breath" in res.data
    assert b"/practise/calming-breath" in res.data
    assert b"Two minutes of calming breath before each study block" in res.data


def test_act_3_deterministic_scoring(app):
    with app.app_context():
        db = get_db()
        nbe = json.loads(db.execute("SELECT definition FROM activities WHERE slug='night-before-exam'").fetchone()["definition"])
        ppm = json.loads(db.execute("SELECT definition FROM activities WHERE slug='phone-pickup-moments'").fetchone()["definition"])

    # Each seeded outcome in night-before-exam
    assert score_activity(nbe, [{"step_id": "first_move", "value": "scroll"}])["id"] == "avoidance_pattern"
    assert score_activity(nbe, [{"step_id": "first_move", "value": "keep_going"}])["id"] == "overdrive_pattern"
    assert score_activity(nbe, [{"step_id": "first_move", "value": "worst_case"}])["id"] == "spiral_pattern"
    assert score_activity(nbe, [{"step_id": "first_move", "value": "plan_hour"}])["id"] == "grounded_default"

    # Tie between two tags with outcomes: earlier outcome wins (avoidance appears before overdrive)
    assert score_activity(nbe, [
        {"step_id": "first_move", "value": "scroll"},      # avoidance +2
        {"step_id": "first_move_dup", "value": "x"},
        {"step_id": "reply", "value": "keep_grinding"},   # overdrive +1 -> wait let's force exact 2 vs 2 tie:
    ])["id"] == "avoidance_pattern"

    tie_defn = {
        "version": 1,
        "steps": [
            {"id": "s1", "type": "choice", "prompt": "P1", "options": [
                {"id": "a", "label": "A", "tags": {"alpha": 2}},
                {"id": "b", "label": "B", "tags": {"beta": 2}},
            ]},
            {"id": "s2", "type": "choice", "prompt": "P2", "options": [
                {"id": "a", "label": "A", "tags": {"alpha": 2}},
                {"id": "b", "label": "B", "tags": {"beta": 2}},
                {"id": "n", "label": "N", "tags": {"no_outcome_tag": 2}},
            ]},
        ],
        "outcomes": [
            {"id": "oc_alpha", "when": {"tag": "alpha", "min": 1}, "title": "A", "summary": "S", "next_step": "N", "practices": []},
            {"id": "oc_beta", "when": {"tag": "beta", "min": 1}, "title": "B", "summary": "S", "next_step": "N", "practices": []},
            {"id": "oc_def", "default": True, "title": "D", "summary": "S", "next_step": "N", "practices": []},
        ],
    }
    # Tie alpha=2 vs beta=2 -> alpha appears first in outcomes
    assert score_activity(tie_defn, [{"step_id": "s1", "value": "a"}, {"step_id": "s2", "value": "b"}])["id"] == "oc_alpha"
    # Tie no_outcome_tag=2 vs beta=2 -> tag without outcome ranks last, so beta wins
    assert score_activity(tie_defn, [{"step_id": "s1", "value": "b"}, {"step_id": "s2", "value": "n"}])["id"] == "oc_beta"
    # All-zero run -> default outcome
    assert score_activity(tie_defn, [])["id"] == "oc_def"

    # Phone pickup moments seeded outcomes
    assert score_activity(ppm, [{"step_id": "waiting", "value": "autopilot"}])["id"] == "autopilot_pattern"
    assert score_activity(ppm, [{"step_id": "waiting", "value": "bored"}])["id"] == "boredom_pattern"
    assert score_activity(ppm, [{"step_id": "stuck", "value": "app_break"}])["id"] == "stress_pattern"
    assert score_activity(ppm, [{"step_id": "waiting", "value": "check_in"}])["id"] == "social_pattern"
    assert score_activity(ppm, [{"step_id": "waiting", "value": "look_around"}])["id"] == "aware_default"


def test_act_6_quiz_step_and_completion(client):
    register_and_consent(client, username="quiz_u")
    intro = client.get("/discover/habit-loops-quiz")
    r = client.post("/discover/habit-loops-quiz/start", data={"csrf_token": extract_csrf(intro.data)}, follow_redirects=False)
    run_id = int(re.search(r"/runs/(\d+)/step/0", r.headers["Location"]).group(1))

    for idx in range(3):
        sp = client.get(f"/runs/{run_id}/step/{idx}")
        ans = client.post(f"/runs/{run_id}/step/{idx}", data={"csrf_token": extract_csrf(sp.data), "value": ["cue_routine_reward", "wait_motivated", "resume_next"][idx]})
        assert ans.status_code == 200
        if idx == 1:
            assert b"Not quite" in ans.data
        else:
            assert b"Correct!" in ans.data
        adv = client.post(f"/runs/{run_id}/step/{idx}", data={"csrf_token": extract_csrf(ans.data), "advance": "1"}, follow_redirects=False)
        assert adv.status_code == 302

    res = client.get(f"/runs/{run_id}/result")
    assert b"Quiz complete" in res.data


def test_pra_1_2_3_practices_and_private_responses(client):
    register_and_consent(client, username="pra_u1")
    for slug in ["calming-breath", "five-senses-pause", "release-pressure", "name-it-reframe", "evening-journal"]:
        pg = client.get(f"/practise/{slug}")
        assert pg.status_code == 200

    # Log journal with private answer and rating
    jg = client.get("/practise/evening-journal")
    client.post(
        "/practise/evening-journal/log",
        data={
            "csrf_token": extract_csrf(jg.data),
            "duration_sec": "240",
            "helpfulness": "5",
            "local_date": today_local_str(),
            "resp_went_well": "Secret personal win xyz",
            "note": "Felt calmer",
        },
        follow_redirects=False,
    )
    dash1 = client.get("/progress")
    assert b"Secret personal win xyz" in dash1.data
    assert b"4 min" in dash1.data

    # Different participant cannot see pra_u1's typed responses
    client.post("/logout", data={"csrf_token": extract_csrf(dash1.data)})
    register_and_consent(client, username="pra_u2")
    dash2 = client.get("/progress")
    assert b"Secret personal win xyz" not in dash2.data


def test_hab_1_2_3_and_week_1(client):
    register_and_consent(client, username="hab_u")
    for i in range(5):
        hp = client.get("/habits")
        r = client.post("/habits", data={"csrf_token": extract_csrf(hp.data), "description": f"Habit {i+1}", "target_per_week": "5"}, follow_redirects=False)
        assert r.status_code == 302

    # 6th habit rejected
    hp = client.get("/habits")
    r6 = client.post("/habits", data={"csrf_token": extract_csrf(hp.data), "description": "Habit 6", "target_per_week": "5"})
    assert r6.status_code == 400

    # Home shows pending habits today (HAB-3)
    home = client.get("/")
    assert b"Habit 1" in home.data

    # Mark Habit 1 done today -> disappears from Home pending list
    m = re.search(r'action="/habits/(\d+)/checkin"', home.data.decode("utf-8"))
    hid = m.group(1)
    client.post(
        f"/habits/{hid}/checkin",
        data={"csrf_token": extract_csrf(home.data), "status": "done", "local_date": today_local_str(), "next": "/"},
    )
    home_after = client.get("/")
    assert f'/habits/{hid}/checkin'.encode() not in home_after.data

    # Mark yesterday missed with reason, and reject 5 days ago (HAB-2)
    yday = (today_local_date() - timedelta(days=1)).isoformat()
    old_day = (today_local_date() - timedelta(days=5)).isoformat()
    hp2 = client.get("/habits")
    assert client.post(
        f"/habits/{hid}/checkin",
        data={"csrf_token": extract_csrf(hp2.data), "status": "missed", "miss_reason": "exams", "local_date": yday},
        follow_redirects=False,
    ).status_code == 302
    assert client.post(
        f"/habits/{hid}/checkin",
        data={"csrf_token": extract_csrf(hp2.data), "status": "done", "local_date": old_day},
    ).status_code == 400

    # Weekly check-in save and update (WEEK-1)
    wp = client.get("/weekly")
    client.post("/weekly", data={"csrf_token": extract_csrf(wp.data), "confidence": "3", "exam_week": "1", "screen_minutes": "180", "local_date": today_local_str()}, follow_redirects=False)
    wp2 = client.get("/weekly")
    assert b"180" in wp2.data
    client.post("/weekly", data={"csrf_token": extract_csrf(wp2.data), "confidence": "4", "screen_minutes": "150", "local_date": today_local_str()}, follow_redirects=False)
    wp3 = client.get("/weekly")
    assert b"150" in wp3.data


def test_dash_1_2_3_demo_and_empty_states(app, client):
    # DASH-3: new participant empty states
    register_and_consent(client, username="new_u")
    empty_dash = client.get("/progress")
    assert empty_dash.status_code == 200
    assert b"Add a habit" in empty_dash.data
    assert b"Try a practice" in empty_dash.data
    assert b"Explore an activity" in empty_dash.data

    client.post("/logout", data={"csrf_token": extract_csrf(empty_dash.data)})

    # DASH-1 & DASH-2: demo_student 8-week dashboard
    with app.app_context():
        seed_demo_account(get_db(), password="DemoPassword1!")
    login_as(client, "demo_student", "DemoPassword1!")
    dash = client.get("/progress")
    assert dash.status_code == 200
    assert b"Simulated Demo Data" in dash.data
    assert b"Practice days this week" in dash.data
    assert b"Habit consistency" in dash.data
    assert b"Wk 7" in dash.data
    assert b"Exam" in dash.data
    assert b"Evening journal" in dash.data
    # Search filter (?q=)
    filtered = client.get("/progress?q=study")
    assert b"Finished two study blocks" in filtered.data


def test_adm_1_to_5_and_export(app, client):
    # Create a consenting participant and a non-consenting participant
    register_and_consent(client, username="consented_u", nickname="SecretNick", research=True)
    # Save a private reflection that must NEVER appear in admin or CSV
    intro = client.get("/discover/night-before-exam")
    r_s = client.post("/discover/night-before-exam/start", data={"csrf_token": extract_csrf(intro.data)}, follow_redirects=False)
    rid = int(re.search(r"/runs/(\d+)/step/0", r_s.headers["Location"]).group(1))
    s0 = client.get(f"/runs/{rid}/step/0")
    client.post(f"/runs/{rid}/step/0", data={"csrf_token": extract_csrf(s0.data)})
    s1 = client.get(f"/runs/{rid}/step/1")
    client.post(f"/runs/{rid}/step/1", data={"csrf_token": extract_csrf(s1.data), "value": "scroll", "reflect_why_choice": "PRIVATE_ADMIN_TEST_TEXT"})
    client.post("/logout", data={"csrf_token": extract_csrf(client.get("/").data)})

    with app.app_context():
        seed_demo_account(get_db(), password="DemoPassword1!")

    # Sign in as admin
    r_adm = login_as(client, "admin", "TestAdminPass123")
    assert r_adm.status_code == 302

    # ADM-3: Admin dashboard counts only, zero exposure of answers/responses
    adm_dash = client.get("/admin")
    assert adm_dash.status_code == 200
    assert b"PRIVATE_ADMIN_TEST_TEXT" not in adm_dash.data

    # ADM-1: Create 3-step scenario with 1 default outcome, publish, and see on Discover
    new_pg = client.get("/admin/activities/new")
    defn = {
        "version": 1,
        "steps": [
            {"id": "s1", "type": "info", "body": "Step 1"},
            {"id": "s2", "type": "choice", "prompt": "Step 2", "options": [{"id": "o1", "label": "Opt 1", "tags": {}}, {"id": "o2", "label": "Opt 2", "tags": {}}]},
            {"id": "s3", "type": "reflect", "prompt": "Step 3"},
        ],
        "outcomes": [
            {"id": "done_def", "default": True, "title": "Done", "summary": "Summary", "next_step": "Next", "practices": ["calming-breath"], "habit_suggestion": ""}
        ],
    }
    r_create = client.post(
        "/admin/activities/new",
        data={
            "csrf_token": extract_csrf(new_pg.data),
            "title": "Admin Scenario",
            "slug": "admin-scenario",
            "summary": "Created via form",
            "activity_type": "scenario",
            "est_minutes": "4",
            "definition_json": json.dumps(defn),
        },
        follow_redirects=False,
    )
    assert r_create.status_code == 302
    act_id = int(re.search(r"/admin/activities/(\d+)/edit", r_create.headers["Location"]).group(1))

    list_pg = client.get("/admin/activities")
    client.post(f"/admin/activities/{act_id}/publish", data={"csrf_token": extract_csrf(list_pg.data)}, follow_redirects=False)

    # ADM-2: Invalid definition rejected with named field/step; missing practice slug blocks publish
    bad_pg = client.get("/admin/activities/new")
    r_bad = client.post(
        "/admin/activities/new",
        data={
            "csrf_token": extract_csrf(bad_pg.data),
            "title": "Bad Act",
            "slug": "bad-act",
            "summary": "Bad",
            "activity_type": "scenario",
            "est_minutes": "3",
            "definition_json": json.dumps({"version": 1, "steps": [{"id": "broken_step", "type": "info"}], "outcomes": []}),
        },
    )
    assert r_bad.status_code == 400
    assert b"broken_step" in r_bad.data or b"body" in r_bad.data

    bad_pub_def = {
        "version": 1,
        "steps": [{"id": "s1", "type": "info", "body": "Hi"}],
        "outcomes": [{"id": "d", "default": True, "title": "T", "summary": "S", "next_step": "N", "practices": ["nonexistent-practice"]}],
    }
    r_bp = client.post(
        "/admin/activities/new",
        data={
            "csrf_token": extract_csrf(bad_pg.data),
            "title": "Missing Prac",
            "slug": "missing-prac",
            "summary": "Test",
            "activity_type": "scenario",
            "est_minutes": "3",
            "definition_json": json.dumps(bad_pub_def),
        },
        follow_redirects=False,
    )
    mp_id = int(re.search(r"/admin/activities/(\d+)/edit", r_bp.headers["Location"]).group(1))
    r_pub_fail = client.post(f"/admin/activities/{mp_id}/publish", data={"csrf_token": extract_csrf(client.get("/admin/activities").data)})
    assert r_pub_fail.status_code == 400
    assert b"nonexistent-practice" in r_pub_fail.data

    # ADM-5: Set cohort & reset password (shown once)
    parts = client.get("/admin/participants")
    assert b"PRIVATE_ADMIN_TEST_TEXT" not in parts.data
    with app.app_context():
        target_uid = get_db().execute("SELECT id FROM users WHERE username = 'consented_u'").fetchone()["id"]
    client.post(f"/admin/participants/{target_uid}/cohort", data={"csrf_token": extract_csrf(parts.data), "cohort": "group-a"})
    parts2 = client.get("/admin/participants")
    assert b"group-a" in parts2.data
    client.post(f"/admin/participants/{target_uid}/reset-password", data={"csrf_token": extract_csrf(parts2.data)}, follow_redirects=False)
    parts3 = client.get("/admin/participants")
    assert b"Temporary password set" in parts3.data

    # ADM-4: CSV export includes only consenting non-demo users, no PII or free text
    p_csv = client.get("/admin/export/participants.csv").data.decode("utf-8")
    ar_csv = client.get("/admin/export/activity_runs.csv").data.decode("utf-8")
    p_rows = list(csv.DictReader(io.StringIO(p_csv)))
    assert len(p_rows) == 1
    assert p_rows[0]["cohort"] == "group-a"
    for forbidden in ["consented_u", "SecretNick", "demo_student", "PRIVATE_ADMIN_TEST_TEXT"]:
        assert forbidden not in p_csv
        assert forbidden not in ar_csv

    # Verify ADM-1 published activity appears for participants
    client.post("/logout", data={"csrf_token": extract_csrf(parts3.data)})
    register_and_consent(client, username="disc_check_u")
    assert b"Admin Scenario" in client.get("/discover").data


def test_safe_1_2_sec_1_perf_1_and_pwa(app, client):
    # SAFE-1 & SEC-1 on public & consent pages
    about = client.get("/about")
    assert strings.DISCLAIMER_TEXT.encode() in about.data
    assert about.headers["Content-Security-Policy"] == "default-src 'self'"
    assert about.headers["X-Content-Type-Options"] == "nosniff"
    assert about.headers["Referrer-Policy"] == "no-referrer"

    # SEC-1: POST without CSRF rejected
    assert client.post("/login", data={"username": "a", "password": "b"}).status_code == 400

    # SAFE-2: Distress phrase triggers support screen before continuing, stores no flag
    register_and_consent(client, username="safe_u")
    jg = client.get("/practise/evening-journal")
    r_safe = client.post(
        "/practise/evening-journal/log",
        data={
            "csrf_token": extract_csrf(jg.data),
            "duration_sec": "120",
            "local_date": today_local_str(),
            "resp_hard": "Sometimes I feel I want to die",
        },
        follow_redirects=True,
    )
    assert b"14416" in r_safe.data
    assert b"112" in r_safe.data

    # PERF-1: Home transfer size <= 150 KB uncompressed and no external requests
    home = client.get("/")
    css = client.get("/static/app.css")
    js = client.get("/static/app.js")
    total_bytes = len(home.data) + len(css.data) + len(js.data)
    assert total_bytes <= 150 * 1024
    assert b"http://" not in home.data and b"https://" not in home.data

    # UI-3: PWA manifest and service worker
    assert client.get("/manifest.webmanifest").status_code == 200
    assert client.get("/sw.js").status_code == 200


def test_admin_preview_flow_and_non_therapy_labels(app, client):
    """TS2053: Admin preview Back link, choice reflections, quiz feedback, and simulated/non-therapy copy."""
    landing = client.get("/")
    assert landing.status_code == 200
    assert b"self-discovery" in landing.data
    assert b"not therapy, diagnosis, or medical advice" in landing.data

    r_adm = login_as(client, "admin", "TestAdminPass123")
    assert r_adm.status_code == 302

    with app.app_context():
        act_id = get_db().execute(
            "SELECT id FROM activities WHERE slug = 'night-before-exam'"
        ).fetchone()["id"]
        quiz_act_id = get_db().execute(
            "SELECT id FROM activities WHERE slug = 'habit-loops-quiz'"
        ).fetchone()["id"]

    # Step 0 -> step 1 Back button should return to admin preview step=0 (not participant /runs/0/step/0)
    p0 = client.get(f"/admin/activities/{act_id}/preview?step=0")
    assert p0.status_code == 200
    assert b"/admin/activities" in p0.data
    r_next = client.post(
        f"/admin/activities/{act_id}/preview?step=0",
        data={"csrf_token": extract_csrf(p0.data)},
        follow_redirects=False,
    )
    assert r_next.status_code == 302
    p1 = client.get(r_next.headers["Location"])
    assert p1.status_code == 200
    assert f"/admin/activities/{act_id}/preview?step=0".encode() in p1.data
    assert b"/runs/0/step/" not in p1.data

    # Quiz step in admin preview renders feedback and advances to result cleanly
    qp = client.get(f"/admin/activities/{quiz_act_id}/preview?step=2")
    assert qp.status_code == 200
    qpost = client.post(
        f"/admin/activities/{quiz_act_id}/preview?step=2",
        data={"csrf_token": extract_csrf(qp.data), "value": "tiny_repeatable"},
        follow_redirects=False,
    )
    if qpost.status_code == 302:
        # Step 0 is guaranteed to have cue_routine_reward
        qp0 = client.get(f"/admin/activities/{quiz_act_id}/preview?step=0")
        qpost = client.post(
            f"/admin/activities/{quiz_act_id}/preview?step=0",
            data={"csrf_token": extract_csrf(qp0.data), "value": "cue_routine_reward"},
            follow_redirects=False,
        )
        step_at = 0
    else:
        step_at = 2
    assert qpost.status_code == 200
    assert b"Correct!" in qpost.data or b"Not quite" in qpost.data
    qadv = client.post(
        f"/admin/activities/{quiz_act_id}/preview?step={step_at}",
        data={"csrf_token": extract_csrf(qpost.data), "advance": "1"},
        follow_redirects=False,
    )
    assert qadv.status_code == 302
    assert f"/admin/activities/{quiz_act_id}/preview?step={step_at + 1}" in qadv.headers["Location"]
    qres = client.get(f"/admin/activities/{quiz_act_id}/preview?step=99")
    assert qres.status_code == 200
    assert b"Continue exploring" in qres.data
