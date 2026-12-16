"""Centralized English UI strings for InspireMinds (ready for future localization)."""

APP_NAME = "InspireMinds Bloom"
APP_TAGLINE = "Understand. Practise. Grow."
APP_SUBTITLE = "A personal growth space for college students."

DISCLAIMER_TEXT = (
    "This app is for self-discovery and practice. "
    "It is not therapy, diagnosis or medical advice."
)

DEFAULT_HELPLINE_TEXT = (
    "Tele-MANAS (free, 24 hours): 14416 or 1-800-891-4416. "
    "Emergency: 112."
)

SAFETY_HEADING = "Take a moment — support is here"
SAFETY_BODY = (
    "Thank you for sharing honestly. You do not have to carry heavy feelings alone. "
    "Your entry has been saved privately, and if things feel overwhelming right now, "
    "please consider reaching out to someone you trust or talking with a trained counsellor."
)
SAFETY_CONTINUE_LABEL = "I'm okay to continue later"

PEER_SUPPORT_TITLE = "Peer insight circle"
PEER_SUPPORT_BADGE = "Coming soon"
PEER_SUPPORT_DESC = (
    "An optional, anonymous space to share one takeaway with other students. "
    "Off by default and not active yet."
)

NAV_ITEMS = [
    {"key": "home", "label": "Home", "endpoint": "progress.home"},
    {"key": "discover", "label": "Discover", "endpoint": "discover.index"},
    {"key": "practise", "label": "Practise", "endpoint": "practise.index"},
    {"key": "habits", "label": "Habits", "endpoint": "habits.index"},
    {"key": "progress", "label": "Progress", "endpoint": "progress.dashboard"},
    {"key": "weekly", "label": "Weekly check-in", "endpoint": "weekly.index"},
    {"key": "profile", "label": "Profile", "endpoint": "auth.profile"},
]

MISS_REASONS = [
    ("forgot", "Forgot"),
    ("no_time", "Short on time"),
    ("exams", "Exam week / deadlines"),
    ("tired", "Low energy / tired"),
    ("other", "Something else"),
]

ACTIVITY_TYPE_LABELS = {
    "scenario": "Scenario",
    "experiment": "Experiment",
    "quiz": "Quiz",
    "game": "Interactive challenge",
}

PRACTICE_TYPE_LABELS = {
    "breathing": "Breathing",
    "mindfulness": "Mindfulness",
    "release": "Release exercise",
    "journal": "Journalling",
    "regulation": "Emotional regulation",
}
