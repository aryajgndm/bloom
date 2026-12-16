# Design & Implementation Decisions

This file records every judgement call made while building **InspireMinds (Personal Growth Framework)** where the PRD leaves room for choice or where the design brief clarifies website conventions.

## 1. Mobile-Only Width & Website Navigation
- **Context**: PRD section 13 / UI-2 mentions a bottom tab bar below 768 px and a left sidebar from 1024 px. The Design & Implementation Brief (Section 2) excludes native-app bottom tab bars, and the user subsequently requested: *"stick to a mobile only width"*, *"Stick to one accent color, make the font sizes smaller in places, and ensure there's always enough space around elements. size text proportionally. use clean modern fontfaces"*.
- **Decision**: Constrain `.shell` to a centered mobile-only width (`max-width: 440px`) across all viewport sizes with a sticky top header and toggleable menu drawer (no bottom tab bar and no wide desktop sidebar). Use single-column card stacks (`1fr`), a proportional system-sans type scale (`0.95rem` base, `1.38rem` page titles), and one unified lavender accent (`#ECE7FA` / `#F0ECFA` / `#F6F4FC` / `#7C6EE6`) on `#FAF9FD` and `#FFFFFF` surfaces.

## 2. Design Tokens & Color Palette
- **Context**: PRD section 13 defines `--bg`, `--ink`, `--muted`, `--lime`, `--pink`, `--lavender`, and `--sky` and notes: *"InspireMinds branding is applied later by changing these variables only."* The user requested a single accent color, mobile-only width, and GitHub's color palette.
- **Decision**: Map the theme tokens in `app/static/app.css` to GitHub Primer Light (`--bg: #F6F8FA`, `--surface: #FFFFFF`, `--ink: #1F2328`, `--muted: #59636E`, `--border: #D1D9E0`) with GitHub Blue (`--accent: #0969DA`, soft surfaces `#DDF4FF` and `#F0F7FF`) as the single cohesive accent, preserving WCAG AA contrast (> 5.7:1 on muted text and > 12:1 on primary ink).

## 3. UI-First Staged Build Strategy
- **Context**: User requested building and verifying the interface and user flow across all screens before completing the backend wiring, while following the PRD stack (Flask 3 + Jinja2, SQLite, vanilla CSS/JS, zero external requests).
- **Decision**: Construct the Flask blueprint structure, design system (`app.css`), and all server-rendered Jinja2 templates first with preview/prototype state support so every screen can be inspected at 390×844 and desktop, then implement full SQLite persistence, `jsonschema` validation, deterministic scoring, progress calculations, auth throttling, safety signposting, CSV export, PWA shell, and the automated `pytest` suite.

## 4. Local Date Handling
- **Decision**: Browser JavaScript sets a hidden `local_date` input (`YYYY-MM-DD`) on check-in and practice log forms using the client's local clock (`new Date()`), with server fallback to `Asia/Kolkata` (`ZoneInfo("Asia/Kolkata")`) when absent (e.g. in test client POSTs or no-JS clients).

## 5. Weekly Check-in & Exam Week Integration
- **Decision**: Weekly check-ins key by the Monday `YYYY-MM-DD` of the participant's local week (`week_start`). On the Progress 8-week chart for a habit, any habit week whose date range overlaps a user's `weekly_checkins` record with `exam_week = 1` carries the exam-week marker.

## 6. Seed & Demo Content Determinism
- **Decision**: Seed files in `seed/activities/*.json` and `seed/practices/*.json` strictly follow section 15 schemas and section 19 copy. `python manage.py seed-demo` generates 8 deterministic weeks of synthetic data relative to today's `Asia/Kolkata` date so `DASH-1` and `DASH-2` always display weeks 1–8 including week 7 outlined/labelled and weeks 5–6 marked as exam weeks.

## 7. Security & Privacy Boundaries
- **Decision**: CSRF tokens are generated per session with `secrets.token_urlsafe(32)` and verified on every `POST` (including login/register/logout/admin/delete). Login throttling uses an in-memory per-username sliding 15-minute window (5 failures max, 6th refused). Safety phrase matching runs case-insensitively on all free-text fields without logging or persisting any flag or matched text.
