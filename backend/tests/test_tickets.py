from concurrent.futures import ThreadPoolExecutor

import pytest
from alembic import command

from app.db import engine
from tests.conftest import browser, customer, open_ticket, staff_member

ACTIONS = [
    ("get", "/api/tickets/{id}", None),
    ("post", "/api/tickets/{id}/messages", {"body": "hello"}),
    ("post", "/api/tickets/{id}/close", None),
]


@pytest.mark.parametrize(("method", "path", "body"), ACTIONS)
def test_someone_elses_ticket_looks_missing(method, path, body):
    ticket = open_ticket(customer("ada"))
    bob = customer("bob")
    theirs = bob.request(method, path.format(id=ticket), json=body)
    missing = bob.request(method, path.format(id=999_999), json=body)
    assert theirs.status_code == missing.status_code == 404
    assert theirs.json() == missing.json()


@pytest.mark.parametrize(("method", "path", "body"), [*ACTIONS, ("get", "/api/tickets", None)])
def test_nothing_works_without_a_login(method, path, body):
    ticket = open_ticket(customer("ada"))
    assert browser().request(method, path.format(id=ticket), json=body).status_code == 401


def test_a_list_holds_only_what_the_user_may_see():
    ada, bob = customer("ada"), customer("bob")
    open_ticket(ada, "Ada's")
    open_ticket(bob, "Bob's")
    assert [t["subject"] for t in ada.get("/api/tickets").json()] == ["Ada's"]
    assert [t["subject"] for t in staff_member("sam").get("/api/tickets").json()] == ["Ada's", "Bob's"]


def test_customers_cannot_claim_and_staff_cannot_open():
    ada, sam = customer("ada"), staff_member("sam")
    ticket = open_ticket(ada)
    assert ada.post(f"/api/tickets/{ticket}/claim").status_code == 403
    assert sam.post("/api/tickets", json={"subject": "x", "body": "y"}).status_code == 403


def test_the_status_says_who_has_to_act():
    ada, sam = customer("ada"), staff_member("sam")
    ticket = open_ticket(ada)

    def status(client, path, body=None):
        return client.post(f"/api/tickets/{ticket}/{path}", json=body).json()["status"]

    assert status(sam, "messages", {"body": "Try this."}) == "answered"
    assert status(ada, "messages", {"body": "Still broken."}) == "open"
    assert status(ada, "close") == "closed"
    assert status(ada, "messages", {"body": "It is back."}) == "open"


def test_staff_see_the_longest_waiting_ticket_first():
    ada, sam = customer("ada"), staff_member("sam")
    first, second = open_ticket(ada, "first"), open_ticket(ada, "second")
    ada.post(f"/api/tickets/{first}/messages", json={"body": "one more thing"})
    assert [t["id"] for t in sam.get("/api/tickets?status=open").json()] == [second, first]


def test_a_claimed_ticket_stays_with_the_first():
    ticket = open_ticket(customer("ada"))
    sam, kim = staff_member("sam"), staff_member("kim")
    assert sam.post(f"/api/tickets/{ticket}/claim").json()["assignee"]["name"] == "Sam"
    refused = kim.post(f"/api/tickets/{ticket}/claim")
    assert (refused.status_code, refused.json()["detail"]) == (409, "Sam already has this ticket.")
    assert sam.post(f"/api/tickets/{ticket}/claim").status_code == 200


@pytest.mark.skipif(engine.dialect.name != "postgresql", reason="needs real concurrent writers")
def test_of_many_clicks_at_once_exactly_one_wins():
    ticket = open_ticket(customer("ada"))
    team = [staff_member(f"s{n}") for n in range(8)]
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda c: c.post(f"/api/tickets/{ticket}/claim").status_code, team))
    assert sorted(codes) == [200] + [409] * 7


@pytest.mark.parametrize(
    "body", [{"subject": " ", "body": "x"}, {"subject": "x" * 121, "body": "x"}, {"subject": "x"}]
)
def test_bad_tickets_are_rejected(body):
    assert customer("ada").post("/api/tickets", json=body).status_code == 422


def test_migrations_match_the_models(schema):
    command.check(schema)
