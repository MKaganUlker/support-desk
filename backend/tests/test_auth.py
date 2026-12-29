from datetime import timedelta

import pytest
from sqlalchemy import select, update

from app import auth
from app.db import LoginSession, SessionLocal, User, now
from tests.conftest import PASSWORD, browser, customer


def login(client, email="ada@example.com", password=PASSWORD):
    return client.post("/api/login", json={"email": email, "password": password})


def test_register_logs_in_and_never_returns_the_password():
    client = customer("ada")
    me = client.get("/api/me").json()
    assert (me["email"], me["role"]) == ("ada@example.com", "customer")
    assert set(me) == {"id", "name", "role", "email"}


def test_nobody_can_register_as_staff():
    data = {"email": "eve@example.com", "name": "Eve", "password": PASSWORD, "role": "staff"}
    assert browser().post("/api/register", json=data).json()["role"] == "customer"


@pytest.mark.parametrize("change", [{"password": "short"}, {"email": "not-an-email"}, {"name": "   "}])
def test_bad_registrations_are_rejected(change):
    data = {"email": "ada@example.com", "name": "Ada", "password": PASSWORD} | change
    assert browser().post("/api/register", json=data).status_code == 422


def test_an_email_is_one_account_whatever_its_case():
    customer("ada")
    data = {"email": "ADA@Example.com", "name": "Other", "password": PASSWORD}
    assert browser().post("/api/register", json=data).status_code == 409
    assert login(browser(), "ADA@Example.com").status_code == 200


def test_wrong_email_and_wrong_password_look_the_same():
    customer("ada")
    known, unknown = login(browser(), password="wrong password"), login(browser(), "nobody@example.com")
    assert known.status_code == unknown.status_code == 401
    assert known.json() == unknown.json()


def test_the_database_holds_neither_the_password_nor_the_cookie():
    token = customer("ada").cookies["session"]
    with SessionLocal() as db:
        assert db.scalar(select(User)).password_hash.startswith("$argon2id$")
        assert db.scalar(select(LoginSession)).token_hash == auth.digest(token) != token


def test_the_cookie_is_hidden_from_scripts():
    customer("ada")
    header = login(browser()).headers["set-cookie"].lower()
    assert "httponly" in header and "samesite=lax" in header


def test_logout_ends_the_session_on_the_server():
    client = customer("ada")
    stolen = client.cookies["session"]
    assert client.post("/api/logout").status_code == 204
    thief = browser()
    thief.cookies.set("session", stolen)
    assert thief.get("/api/me").status_code == 401


def test_an_old_session_stops_working():
    client = customer("ada")
    with SessionLocal() as db:
        db.execute(update(LoginSession).values(expires_at=now() - timedelta(seconds=1)))
        db.commit()
    assert client.get("/api/me").status_code == 401


def test_guessing_is_stopped_even_with_the_right_password_at_last():
    customer("ada")
    client = browser()
    assert [login(client, password="guess").status_code for _ in range(5)] == [401] * 5
    assert login(client).status_code == 429
    customer("bob")
    assert login(client, "bob@example.com").status_code == 200


def test_a_successful_login_clears_the_failures():
    customer("ada")
    client = browser()
    for _ in range(2):
        for _ in range(4):
            login(client, password="guess")
        assert login(client).status_code == 200


def test_another_site_cannot_use_the_cookie():
    client = customer("ada")
    del client.headers["X-Requested-With"]
    assert client.post("/api/tickets", json={"subject": "x", "body": "y"}).status_code == 403
    assert client.get("/api/tickets").status_code == 200
