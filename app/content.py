"""Content validation (jsonschema), deterministic scoring, and seed loading."""

import json
import os
import re

import jsonschema

from app.db import now_utc_iso

SNAKE_ID_RE = re.compile(r"^[a-z0-9_]+$")

ACTIVITY_SCHEMA = {
    "type": "object",
    "required": ["version", "steps", "outcomes"],
    "additionalProperties": False,
    "properties": {
        "version": {"type": "integer", "const": 1},
        "steps": {
            "type": "array",
            "minItems": 1,
            "maxItems": 25,
            "items": {"type": "object"},
        },
        "outcomes": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": ["id", "title", "summary", "next_step", "practices"],
                "properties": {
                    "id": {"type": "string", "minLength": 1, "maxLength": 80},
                    "title": {"type": "string", "minLength": 1, "maxLength": 600},
                    "summary": {"type": "string", "minLength": 1, "maxLength": 600},
                    "next_step": {"type": "string", "minLength": 1, "maxLength": 600},
                    "practices": {
                        "type": "array",
                        "items": {"type": "string", "minLength": 1},
                    },
                    "habit_suggestion": {"type": "string", "maxLength": 120},
                    "default": {"type": "boolean"},
                    "when": {
                        "type": "object",
                        "required": ["tag"],
                        "additionalProperties": False,
                        "properties": {
                            "tag": {"type": "string", "minLength": 1},
                            "min": {"type": "integer", "minimum": 1},
                        },
                    },
                },
            },
        },
    },
}

STEP_SCHEMAS = {
    "info": {
        "type": "object",
        "required": ["id", "type", "body"],
        "additionalProperties": False,
        "properties": {
            "id": {"type": "string", "pattern": r"^[a-z0-9_]+$"},
            "type": {"const": "info"},
            "title": {"type": "string", "maxLength": 600},
            "body": {"type": "string", "minLength": 1, "maxLength": 600},
        },
    },
    "reflect": {
        "type": "object",
        "required": ["id", "type", "prompt"],
        "additionalProperties": False,
        "properties": {
            "id": {"type": "string", "pattern": r"^[a-z0-9_]+$"},
            "type": {"const": "reflect"},
            "prompt": {"type": "string", "minLength": 1, "maxLength": 600},
        },
    },
    "scale": {
        "type": "object",
        "required": ["id", "type", "prompt", "min_label", "max_label"],
        "additionalProperties": False,
        "properties": {
            "id": {"type": "string", "pattern": r"^[a-z0-9_]+$"},
            "type": {"const": "scale"},
            "prompt": {"type": "string", "minLength": 1, "maxLength": 600},
            "min_label": {"type": "string", "minLength": 1, "maxLength": 600},
            "max_label": {"type": "string", "minLength": 1, "maxLength": 600},
            "tag": {"type": "string", "minLength": 1},
        },
    },
    "choice": {
        "type": "object",
        "required": ["id", "type", "prompt", "options"],
        "additionalProperties": False,
        "properties": {
            "id": {"type": "string", "pattern": r"^[a-z0-9_]+$"},
            "type": {"const": "choice"},
            "prompt": {"type": "string", "minLength": 1, "maxLength": 600},
            "options": {
                "type": "array",
                "minItems": 2,
                "items": {
                    "type": "object",
                    "required": ["id", "label", "tags"],
                    "additionalProperties": False,
                    "properties": {
                        "id": {"type": "string", "minLength": 1},
                        "label": {"type": "string", "minLength": 1, "maxLength": 600},
                        "tags": {
                            "type": "object",
                            "additionalProperties": {"type": "integer"},
                        },
                    },
                },
            },
            "reflect": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["id", "prompt"],
                    "additionalProperties": False,
                    "properties": {
                        "id": {"type": "string", "minLength": 1},
                        "prompt": {"type": "string", "minLength": 1, "maxLength": 600},
                    },
                },
            },
        },
    },
    "quiz": {
        "type": "object",
        "required": ["id", "type", "prompt", "options", "explanation"],
        "additionalProperties": False,
        "properties": {
            "id": {"type": "string", "pattern": r"^[a-z0-9_]+$"},
            "type": {"const": "quiz"},
            "prompt": {"type": "string", "minLength": 1, "maxLength": 600},
            "explanation": {"type": "string", "minLength": 1, "maxLength": 600},
            "options": {
                "type": "array",
                "minItems": 2,
                "items": {
                    "type": "object",
                    "required": ["id", "label", "correct"],
                    "additionalProperties": False,
                    "properties": {
                        "id": {"type": "string", "minLength": 1},
                        "label": {"type": "string", "minLength": 1, "maxLength": 600},
                        "correct": {"type": "boolean"},
                    },
                },
            },
        },
    },
}

PRACTICE_SCHEMAS = {
    "breathing": {
        "type": "object",
        "required": ["version", "intro", "closing", "pattern"],
        "additionalProperties": False,
        "properties": {
            "version": {"type": "integer", "const": 1},
            "intro": {"type": "string", "minLength": 1, "maxLength": 600},
            "closing": {"type": "string", "minLength": 1, "maxLength": 600},
            "pattern": {
                "type": "object",
                "required": ["inhale", "hold_in", "exhale", "hold_out", "rounds"],
                "additionalProperties": False,
                "properties": {
                    "inhale": {"type": "integer", "minimum": 1, "maximum": 30},
                    "hold_in": {"type": "integer", "minimum": 0, "maximum": 30},
                    "exhale": {"type": "integer", "minimum": 1, "maximum": 30},
                    "hold_out": {"type": "integer", "minimum": 0, "maximum": 30},
                    "rounds": {"type": "integer", "minimum": 1, "maximum": 30},
                },
            },
        },
    },
    "mindfulness": {
        "type": "object",
        "required": ["version", "intro", "closing", "steps"],
        "additionalProperties": False,
        "properties": {
            "version": {"type": "integer", "const": 1},
            "intro": {"type": "string", "minLength": 1, "maxLength": 600},
            "closing": {"type": "string", "minLength": 1, "maxLength": 600},
            "steps": {
                "type": "array",
                "minItems": 1,
                "maxItems": 25,
                "items": {
                    "type": "object",
                    "required": ["text", "seconds"],
                    "additionalProperties": False,
                    "properties": {
                        "text": {"type": "string", "minLength": 1, "maxLength": 600},
                        "seconds": {"type": "integer", "minimum": 5, "maximum": 600},
                    },
                },
            },
        },
    },
    "guided": {
        "type": "object",
        "required": ["version", "intro", "closing", "steps"],
        "additionalProperties": False,
        "properties": {
            "version": {"type": "integer", "const": 1},
            "intro": {"type": "string", "minLength": 1, "maxLength": 600},
            "closing": {"type": "string", "minLength": 1, "maxLength": 600},
            "steps": {
                "type": "array",
                "minItems": 1,
                "maxItems": 25,
                "items": {
                    "type": "object",
                    "required": ["id", "prompt", "input"],
                    "additionalProperties": False,
                    "properties": {
                        "id": {"type": "string", "pattern": r"^[a-z0-9_]+$"},
                        "prompt": {"type": "string", "minLength": 1, "maxLength": 600},
                        "input": {"type": "string", "enum": ["none", "text", "scale"]},
                    },
                },
            },
        },
    },
}


class ContentValidationError(ValueError):
    """Raised when an activity or practice definition fails validation."""


def _fmt_json_error(err: jsonschema.ValidationError, prefix: str = "") -> str:
    path = ".".join(str(p) for p in err.path)
    loc = f"{prefix}.{path}" if prefix and path else (path or prefix or "definition")
    return f"Validation error at '{loc}': {err.message}"


def validate_activity_definition(defn: dict) -> None:
    """Validate an activity JSON definition against section 15.1."""
    if not isinstance(defn, dict):
        raise ContentValidationError("Activity definition must be a JSON object.")

    try:
        jsonschema.validate(instance=defn, schema=ACTIVITY_SCHEMA)
    except jsonschema.ValidationError as exc:
        raise ContentValidationError(_fmt_json_error(exc)) from exc

    seen_ids = set()
    for idx, step in enumerate(defn["steps"]):
        step_label = f"step {idx + 1} ({step.get('id', 'unknown')})"
        stype = step.get("type")
        if stype not in STEP_SCHEMAS:
            raise ContentValidationError(
                f"Invalid type in {step_label}: '{stype}' is not supported."
            )
        try:
            jsonschema.validate(instance=step, schema=STEP_SCHEMAS[stype])
        except jsonschema.ValidationError as exc:
            raise ContentValidationError(_fmt_json_error(exc, step_label)) from exc

        sid = step["id"]
        if sid in seen_ids:
            raise ContentValidationError(
                f"Duplicate step id '{sid}' at {step_label}."
            )
        seen_ids.add(sid)

        if stype == "quiz":
            if not any(opt.get("correct") for opt in step["options"]):
                raise ContentValidationError(
                    f"Quiz {step_label} must mark at least one option as correct."
                )

    defaults = 0
    seen_outcomes = set()
    for idx, oc in enumerate(defn["outcomes"]):
        oc_label = f"outcome {idx + 1} ({oc.get('id', 'unknown')})"
        if oc["id"] in seen_outcomes:
            raise ContentValidationError(f"Duplicate outcome id '{oc['id']}' at {oc_label}.")
        seen_outcomes.add(oc["id"])

        is_default = oc.get("default") is True
        has_when = "when" in oc
        if is_default and has_when:
            raise ContentValidationError(
                f"Default {oc_label} must not define a 'when' condition."
            )
        if not is_default and not has_when:
            raise ContentValidationError(
                f"Non-default {oc_label} must define a 'when' condition with a tag."
            )
        if is_default:
            defaults += 1

    if defaults != 1:
        raise ContentValidationError(
            f"Activity outcomes must include exactly 1 default outcome (found {defaults})."
        )


def validate_practice_definition(practice_type: str, defn: dict) -> None:
    """Validate a practice JSON definition against section 15.2."""
    if not isinstance(defn, dict):
        raise ContentValidationError("Practice definition must be a JSON object.")

    schema_key = (
        practice_type if practice_type in ("breathing", "mindfulness") else "guided"
    )
    if practice_type not in ("breathing", "mindfulness", "release", "journal", "regulation"):
        raise ContentValidationError(f"Unsupported practice_type '{practice_type}'.")

    try:
        jsonschema.validate(instance=defn, schema=PRACTICE_SCHEMAS[schema_key])
    except jsonschema.ValidationError as exc:
        raise ContentValidationError(_fmt_json_error(exc)) from exc

    if schema_key == "guided":
        seen = set()
        for idx, step in enumerate(defn["steps"]):
            sid = step["id"]
            if sid in seen:
                raise ContentValidationError(
                    f"Duplicate step id '{sid}' at step {idx + 1}."
                )
            seen.add(sid)


def check_activity_publishable(db, defn: dict) -> list[str]:
    """Return list of missing or unpublished practice slugs referenced by outcomes."""
    slugs = []
    for oc in defn.get("outcomes", []):
        for slug in oc.get("practices", []):
            if slug not in slugs:
                slugs.append(slug)

    missing = []
    for slug in slugs:
        row = db.execute(
            "SELECT status FROM practices WHERE slug = ?", (slug,)
        ).fetchone()
        if row is None or row["status"] != "published":
            missing.append(slug)
    return missing


def score_activity(defn: dict, answers: list[dict]) -> dict:
    """Apply section 15.1 deterministic scoring rules and return winning outcome."""
    steps_by_id = {s["id"]: s for s in defn.get("steps", [])}
    tag_points: dict[str, int] = {}

    for ans in answers:
        step = steps_by_id.get(ans.get("step_id"))
        if not step:
            continue
        stype = step["type"]
        val = ans.get("value")
        if stype == "choice" and val:
            for opt in step.get("options", []):
                if opt["id"] == val:
                    for tag, pts in opt.get("tags", {}).items():
                        tag_points[tag] = tag_points.get(tag, 0) + int(pts)
                    break
        elif stype == "scale" and step.get("tag") and val not in (None, ""):
            try:
                pts = int(val)
                tag = step["tag"]
                tag_points[tag] = tag_points.get(tag, 0) + pts
            except (TypeError, ValueError):
                pass

    outcomes = defn["outcomes"]
    default_outcome = next(oc for oc in outcomes if oc.get("default") is True)

    if not tag_points:
        return default_outcome

    outcome_order_by_tag: dict[str, tuple[int, dict]] = {}
    for idx, oc in enumerate(outcomes):
        if "when" in oc and oc["when"].get("tag"):
            tag = oc["when"]["tag"]
            if tag not in outcome_order_by_tag:
                outcome_order_by_tag[tag] = (idx, oc)

    # Sort tags by: (-points, has_no_outcome, outcome_order_index)
    ranked_tags = sorted(
        tag_points.keys(),
        key=lambda t: (
            -tag_points[t],
            0 if t in outcome_order_by_tag else 1,
            outcome_order_by_tag[t][0] if t in outcome_order_by_tag else 999999,
        ),
    )

    top_tag = ranked_tags[0]
    top_score = tag_points[top_tag]
    if top_tag in outcome_order_by_tag:
        oc = outcome_order_by_tag[top_tag][1]
        min_pts = int(oc["when"].get("min", 1))
        if top_score >= min_pts:
            return oc

    return default_outcome


def load_seed_directory(db, seed_dir: str) -> dict:
    """Validate and upsert topics, practices, and activities from seed JSON files."""
    topics_path = os.path.join(seed_dir, "topics.json")
    topic_map = {}
    if os.path.exists(topics_path):
        with open(topics_path, "r", encoding="utf-8") as f:
            topics = json.load(f)
        for t in topics:
            db.execute(
                """
                INSERT INTO topics (slug, name) VALUES (?, ?)
                ON CONFLICT(slug) DO UPDATE SET name = excluded.name
                """,
                (t["slug"], t["name"]),
            )
        for row in db.execute("SELECT id, slug FROM topics").fetchall():
            topic_map[row["slug"]] = row["id"]

    practices_dir = os.path.join(seed_dir, "practices")
    p_count = 0
    if os.path.isdir(practices_dir):
        for fname in sorted(os.listdir(practices_dir)):
            if not fname.endswith(".json"):
                continue
            with open(os.path.join(practices_dir, fname), "r", encoding="utf-8") as f:
                data = json.load(f)
            validate_practice_definition(data["practice_type"], data["definition"])
            topic_id = topic_map.get(data.get("topic"))
            db.execute(
                """
                INSERT INTO practices (
                    slug, title, summary, topic_id, practice_type,
                    est_minutes, definition, status, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(slug) DO UPDATE SET
                    title = excluded.title,
                    summary = excluded.summary,
                    topic_id = excluded.topic_id,
                    practice_type = excluded.practice_type,
                    est_minutes = excluded.est_minutes,
                    definition = excluded.definition,
                    status = excluded.status,
                    updated_at = excluded.updated_at
                """,
                (
                    data["slug"],
                    data["title"],
                    data["summary"],
                    topic_id,
                    data["practice_type"],
                    int(data.get("est_minutes", 3)),
                    json.dumps(data["definition"]),
                    data.get("status", "published"),
                    now_utc_iso(),
                ),
            )
            p_count += 1

    activities_dir = os.path.join(seed_dir, "activities")
    a_count = 0
    if os.path.isdir(activities_dir):
        for fname in sorted(os.listdir(activities_dir)):
            if not fname.endswith(".json"):
                continue
            with open(os.path.join(activities_dir, fname), "r", encoding="utf-8") as f:
                data = json.load(f)
            validate_activity_definition(data["definition"])
            missing = check_activity_publishable(db, data["definition"])
            if data.get("status", "published") == "published" and missing:
                raise ContentValidationError(
                    f"Activity '{data['slug']}' references missing/unpublished practices: {', '.join(missing)}"
                )
            topic_id = topic_map.get(data.get("topic"))
            db.execute(
                """
                INSERT INTO activities (
                    slug, title, summary, topic_id, activity_type,
                    est_minutes, definition, status, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(slug) DO UPDATE SET
                    title = excluded.title,
                    summary = excluded.summary,
                    topic_id = excluded.topic_id,
                    activity_type = excluded.activity_type,
                    est_minutes = excluded.est_minutes,
                    definition = excluded.definition,
                    status = excluded.status,
                    updated_at = excluded.updated_at
                """,
                (
                    data["slug"],
                    data["title"],
                    data["summary"],
                    topic_id,
                    data["activity_type"],
                    int(data.get("est_minutes", 5)),
                    json.dumps(data["definition"]),
                    data.get("status", "published"),
                    now_utc_iso(),
                ),
            )
            a_count += 1

    db.commit()
    return {"topics": len(topic_map), "practices": p_count, "activities": a_count}
