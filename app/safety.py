"""Safety net for distress phrase matching and helpline signposting."""

import os
from urllib.parse import urlparse

from flask import Blueprint, redirect, render_template, request, url_for

from app import strings

bp = Blueprint("safety", __name__, url_prefix="/safety")

# Case-insensitive safety net phrase list (InspireMinds can extend this list).
# Never logs matched text and never stores any flag in the database.
DISTRESS_PHRASES = [
    "kill myself",
    "suicide",
    "end my life",
    "want to die",
    "self harm",
    "self-harm",
    "hurt myself",
    "no reason to live",
    "better off dead",
]


def get_helpline_text() -> str:
    """Return configured HELPLINE_TEXT or the India Tele-MANAS default."""
    return os.environ.get("HELPLINE_TEXT") or strings.DEFAULT_HELPLINE_TEXT


def contains_distress(texts: str | list[str] | tuple[str, ...]) -> bool:
    """Return True if any provided text matches the distress phrase list."""
    if isinstance(texts, str):
        items = [texts]
    else:
        items = list(texts)
    for item in items:
        if not item:
            continue
        lowered = item.lower()
        for phrase in DISTRESS_PHRASES:
            if phrase in lowered:
                return True
    return False


def safe_local_next(target: str | None, fallback: str) -> str:
    """Allow only local relative paths for post-support continuation."""
    if not target:
        return fallback
    parsed = urlparse(target)
    if parsed.scheme or parsed.netloc or not target.startswith("/") or target.startswith("//"):
        return fallback
    return target


@bp.route("/support")
def support():
    """Render the gentle support and helpline signposting screen."""
    continue_url = safe_local_next(request.args.get("next"), url_for("progress.home"))
    return render_template(
        "safety/support.html",
        helpline_text=get_helpline_text(),
        continue_url=continue_url,
        active_nav="",
    )


def render_support_screen(continue_url: str):
    """Redirect safely to the support screen preserving the continuation URL."""
    safe_next = safe_local_next(continue_url, url_for("progress.home"))
    return redirect(url_for("safety.support", next=safe_next))
