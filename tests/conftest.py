"""Pytest fixtures for InspireMinds acceptance tests."""

import os
import re
import sys

import pytest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app import create_app
from app.auth import clear_login_throttle
from app.content import load_seed_directory
from app.db import get_db, init_db


@pytest.fixture
def app(tmp_path):
    db_file = str(tmp_path / "test.db")
    os.environ["ADMIN_USERNAME"] = "admin"
    os.environ["ADMIN_PASSWORD"] = "TestAdminPass123"
    clear_login_throttle()
    init_db(db_file, reset=True)

    flask_app = create_app({"TESTING": True, "DATABASE": db_file, "SECRET_KEY": "test-secret"})
    with flask_app.app_context():
        db = get_db()
        load_seed_directory(db, os.path.join(ROOT_DIR, "seed"))
    yield flask_app


@pytest.fixture
def client(app):
    return app.test_client()


def extract_csrf(html_bytes: bytes) -> str:
    html = html_bytes.decode("utf-8", errors="ignore")
    m = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    assert m, "CSRF token not found in HTML"
    return m.group(1)


def register_and_consent(client, username="student1", password="Password123!", nickname="Stu", research=False):
    resp = client.get("/register")
    csrf = extract_csrf(resp.data)
    r = client.post(
        "/register",
        data={
            "csrf_token": csrf,
            "username": username,
            "password": password,
            "nickname": nickname,
            "year_of_study": "2",
        },
        follow_redirects=False,
    )
    assert r.status_code == 302
    c_page = client.get("/consent")
    c_csrf = extract_csrf(c_page.data)
    data = {"csrf_token": c_csrf, "consent_use": "1"}
    if research:
        data["consent_research"] = "1"
    r2 = client.post("/consent", data=data, follow_redirects=False)
    assert r2.status_code == 302
    return r2


def login_as(client, username, password):
    resp = client.get("/login")
    csrf = extract_csrf(resp.data)
    return client.post(
        "/login",
        data={"csrf_token": csrf, "username": username, "password": password},
        follow_redirects=False,
    )
