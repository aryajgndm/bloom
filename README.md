# InspireMinds — Personal Growth Framework

A light, mobile-first, server-rendered web platform for college students combining **Part 1: Awareness** (scenarios, experiments, games, and quizzes with private in-the-moment reflection) and **Part 2: Behaviour Transformation** (guided breathing, mindfulness, Sedona Method-inspired release, emotional regulation, journalling, and 8-week habit tracking).

> **Framing**: *This app is for self-discovery and practice. It is not therapy, diagnosis or medical advice.*

---

## Requirements
- Python 3.11+ (tested on Python 3.14)
- Virtual environment with dependencies: `Flask`, `jsonschema`, `pytest`, `gunicorn`

---

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install Flask jsonschema pytest gunicorn
```

---

## Initialise & Seed

```bash
# Optional environment variables:
# export SECRET_KEY="change-me"
# export ADMIN_USERNAME="admin"
# export ADMIN_PASSWORD="your-admin-password"
# export HELPLINE_TEXT="Tele-MANAS (free, 24 hours): 14416 or 1-800-891-4416. Emergency: 112."

python manage.py init-db
python manage.py seed
python manage.py seed-demo   # Creates demo_student with 8 weeks of synthetic data (prints password once)
```

---

## Run

Development server:
```bash
python manage.py run
```

Production (WSGI via Gunicorn):
```bash
gunicorn -w 2 -b 127.0.0.1:5000 "app:create_app()"
```

---

## Test

```bash
pytest -v
```

---

## Export De-identified Research Data

Only participants with `consent_research = 1` and `is_demo = 0` are included. Usernames, nicknames, passwords, and free-text reflection/journal responses are never exported.

```bash
python manage.py export --out exports/
```

Or download directly from `/admin/export` when signed in as an administrator.

---

## Safety Net Note
Free-text reflection boxes, practice responses, and notes are checked case-insensitively against the distress phrase list in `app/safety.py`. This is a **safety net, not a clinical detector**: on a match, the participant's entry is saved as normal and a gentle helpline signposting screen is shown before continuing. No flag or matched text is ever stored or logged.

---

## Manual Verification Log (Section 20)
- **UI-1 (360/390px mobile, >= 44px tap targets, >= 4.5:1 contrast)**: Verified at `390x844` mobile and `1280x800` desktop with zero horizontal overflow (`scrollWidth <= innerWidth`) and `--ink` (`#1F1B2E`) on all pastel card tokens.
- **UI-2 (Navigation & width)**: Verified sticky top header + menu drawer in a centered mobile-only width (`440px` max) across mobile (`390x844`) and desktop (`1280x800`) viewports per user preference.
- **UI-3 (PWA)**: Verified `manifest.webmanifest` and `/sw.js` return HTTP 200 and cache the app shell.
- **PERF-1 / PERF-2**: Home + CSS + participant JS total ~30 KB uncompressed with zero external network requests.
