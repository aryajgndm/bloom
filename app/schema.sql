PRAGMA foreign_keys = ON;

CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    nickname TEXT NOT NULL,
    year_of_study INTEGER CHECK (year_of_study BETWEEN 1 AND 6),
    role TEXT NOT NULL DEFAULT 'participant' CHECK (role IN ('participant','admin')),
    cohort TEXT,
    research_id TEXT NOT NULL UNIQUE,
    consent_use INTEGER NOT NULL DEFAULT 0,
    consent_research INTEGER NOT NULL DEFAULT 0,
    consent_at TEXT,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE topics (
    id INTEGER PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL
);

CREATE TABLE activities (
    id INTEGER PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    topic_id INTEGER REFERENCES topics(id),
    activity_type TEXT NOT NULL CHECK (activity_type IN ('game','scenario','experiment','quiz')),
    est_minutes INTEGER NOT NULL DEFAULT 5,
    definition TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','published')),
    updated_at TEXT NOT NULL
);

CREATE TABLE practices (
    id INTEGER PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    topic_id INTEGER REFERENCES topics(id),
    practice_type TEXT NOT NULL CHECK (practice_type IN ('breathing','mindfulness','release','journal','regulation')),
    est_minutes INTEGER NOT NULL DEFAULT 3,
    definition TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','published')),
    updated_at TEXT NOT NULL
);

CREATE TABLE activity_runs (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    activity_id INTEGER NOT NULL REFERENCES activities(id),
    definition_snapshot TEXT NOT NULL,
    answers TEXT NOT NULL DEFAULT '[]',
    current_step INTEGER NOT NULL DEFAULT 0,
    outcome_id TEXT,
    started_at TEXT NOT NULL,
    completed_at TEXT,
    local_date TEXT NOT NULL
);

CREATE TABLE practice_logs (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    practice_id INTEGER NOT NULL REFERENCES practices(id),
    logged_at TEXT NOT NULL,
    local_date TEXT NOT NULL,
    duration_sec INTEGER NOT NULL,
    helpfulness INTEGER CHECK (helpfulness BETWEEN 1 AND 5),
    responses TEXT
);

CREATE TABLE habits (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    description TEXT NOT NULL CHECK (length(description) <= 120),
    target_per_week INTEGER NOT NULL CHECK (target_per_week BETWEEN 1 AND 7),
    practice_id INTEGER REFERENCES practices(id),
    activity_run_id INTEGER REFERENCES activity_runs(id),
    started_on TEXT NOT NULL,
    archived_at TEXT
);

CREATE TABLE habit_checkins (
    id INTEGER PRIMARY KEY,
    habit_id INTEGER NOT NULL REFERENCES habits(id) ON DELETE CASCADE,
    local_date TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('done','missed')),
    miss_reason TEXT CHECK (miss_reason IN ('forgot','no_time','exams','tired','other')),
    created_at TEXT NOT NULL,
    UNIQUE (habit_id, local_date)
);

CREATE TABLE weekly_checkins (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    week_start TEXT NOT NULL,
    confidence INTEGER CHECK (confidence BETWEEN 1 AND 5),
    exam_week INTEGER NOT NULL DEFAULT 0,
    screen_minutes INTEGER CHECK (screen_minutes BETWEEN 0 AND 1440),
    created_at TEXT NOT NULL,
    UNIQUE (user_id, week_start)
);

CREATE INDEX idx_runs_user ON activity_runs(user_id);
CREATE INDEX idx_logs_user_date ON practice_logs(user_id, local_date);
CREATE INDEX idx_checkins_habit ON habit_checkins(habit_id, local_date);
