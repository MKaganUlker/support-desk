"""Uses DATABASE_URL when it is set (PostgreSQL in CI), otherwise a temporary SQLite file."""

import os
import secrets
import tempfile

import pytest

if "DATABASE_URL" not in os.environ:
    folder = tempfile.mkdtemp(prefix="desk-").replace("\\", "/")
    os.environ["DATABASE_URL"] = f"sqlite:///{folder}/test.db"
os.environ["SECURE_COOKIE"] = "false"  # the test client speaks plain http

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import auth, staff  # noqa: E402
from app.db import Base, SessionLocal  # noqa: E402
from app.main import app  # noqa: E402

auth.hasher = auth.PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)  # fast, tests only
staff.hasher = auth.hasher
PASSWORD = secrets.token_urlsafe(16)  # new on every run


@pytest.fixture(scope="session", autouse=True)
def schema():
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    return config


@pytest.fixture(autouse=True)
def empty_tables(schema):
    with SessionLocal() as db:
        for table in reversed(Base.metadata.sorted_tables):
            db.execute(table.delete())
        db.commit()


def browser() -> TestClient:
    return TestClient(app, headers={"X-Requested-With": "support-desk"})


def customer(name: str) -> TestClient:
    client = browser()
    data = {"email": f"{name}@example.com", "name": name.title(), "password": PASSWORD}
    assert client.post("/api/register", json=data).status_code == 201
    return client


def staff_member(name: str) -> TestClient:
    staff.create(f"{name}@desk.example.com", name.title(), PASSWORD)
    client = browser()
    data = {"email": f"{name}@desk.example.com", "password": PASSWORD}
    assert client.post("/api/login", json=data).status_code == 200
    return client


def open_ticket(client: TestClient, subject: str = "Broken zip") -> int:
    response = client.post("/api/tickets", json={"subject": subject, "body": "Please help."})
    assert response.status_code == 201
    return response.json()["id"]
