import os
from datetime import datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints
from sqlalchemy import select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app import auth
from app.db import Message, Role, Status, Ticket, User, now

app = FastAPI(title="support-desk")
api = APIRouter(prefix="/api", dependencies=[Depends(auth.same_site)])
Db = Annotated[Session, Depends(auth.get_db)]
Me = Annotated[User, Depends(auth.current_user)]
Staff = Annotated[User, Depends(auth.staff)]
Email = Annotated[EmailStr, AfterValidator(str.lower)]


def line(limit: int):
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=limit)


class LoginIn(BaseModel):
    email: Email
    password: str = Field(max_length=200)


class RegisterIn(LoginIn):
    name: Annotated[str, line(80)]
    password: str = Field(min_length=10, max_length=200)


class MessageIn(BaseModel):
    body: Annotated[str, line(5000)]


class TicketIn(MessageIn):
    subject: Annotated[str, line(120)]


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PersonOut(Out):
    id: int
    name: str
    role: Role


class MeOut(PersonOut):
    email: str


class MessageOut(Out):
    id: int
    body: str
    created_at: datetime
    author: PersonOut


class TicketOut(Out):
    id: int
    subject: str
    status: Status
    created_at: datetime
    updated_at: datetime
    customer: PersonOut
    assignee: PersonOut | None


class TicketDetail(TicketOut):
    messages: list[MessageOut]


# --- accounts


@api.post("/register", status_code=201, response_model=MeOut)
def register(data: RegisterIn, db: Db, response: Response) -> User:
    """Creates a customer. Staff accounts are made on the server (`python -m app.staff`), never here."""
    user = User(
        email=data.email, name=data.name, password_hash=auth.hasher.hash(data.password), role=Role.CUSTOMER
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as error:
        raise HTTPException(409, "This e-mail already has an account.") from error
    auth.start_session(db, user, response)
    return user


@api.post("/login", response_model=MeOut)
def login(data: LoginIn, db: Db, response: Response) -> User:
    user = auth.check_login(db, data.email, data.password)
    auth.start_session(db, user, response)
    return user


@api.post("/logout", status_code=204)
def logout(db: Db, response: Response, session: str | None = Cookie(None)) -> None:
    auth.end_session(db, session, response)


@api.get("/me", response_model=MeOut)
def me(user: Me) -> User:
    return user


# --- tickets


def visible_ticket(ticket_id: int, user: Me, db: Db) -> Ticket:
    """Staff see every ticket, customers their own. Someone else's ticket looks like a missing one."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None or (user.role != Role.STAFF and ticket.customer_id != user.id):
        raise HTTPException(404, "Ticket not found.")
    return ticket


Visible = Annotated[Ticket, Depends(visible_ticket)]


@api.get("/tickets", response_model=list[TicketOut])
def list_tickets(user: Me, db: Db, status: Status | None = None) -> list[Ticket]:
    """Customers: newest first. Staff: the one that has waited longest first."""
    query = select(Ticket).options(joinedload(Ticket.customer), joinedload(Ticket.assignee)).limit(100)
    if status:
        query = query.where(Ticket.status == status)
    if user.role == Role.STAFF:
        query = query.order_by(Ticket.updated_at, Ticket.id)
    else:
        query = query.where(Ticket.customer_id == user.id).order_by(
            Ticket.updated_at.desc(), Ticket.id.desc()
        )
    return list(db.scalars(query))


@api.post("/tickets", status_code=201, response_model=TicketDetail)
def open_ticket(data: TicketIn, user: Me, db: Db) -> Ticket:
    if user.role != Role.CUSTOMER:
        raise HTTPException(403, "Only customers open tickets.")
    ticket = Ticket(customer=user, subject=data.subject, messages=[Message(author=user, body=data.body)])
    db.add(ticket)
    db.commit()
    return ticket


@api.get("/tickets/{ticket_id}", response_model=TicketDetail)
def read_ticket(ticket: Visible) -> Ticket:
    return ticket


@api.post("/tickets/{ticket_id}/messages", status_code=201, response_model=TicketDetail)
def reply(data: MessageIn, ticket: Visible, user: Me, db: Db) -> Ticket:
    """Staff replies pass the ticket to the customer; customer messages pass it back, even when closed."""
    ticket.messages.append(Message(author=user, body=data.body))
    ticket.status = Status.ANSWERED if user.role == Role.STAFF else Status.OPEN
    ticket.updated_at = now()
    db.commit()
    return ticket


@api.post("/tickets/{ticket_id}/claim", response_model=TicketDetail)
def claim(ticket_id: int, user: Staff, db: Db) -> Ticket:
    """The check and the write are one statement, so of two people clicking at once exactly one wins."""
    won = db.execute(
        update(Ticket).where(Ticket.id == ticket_id, Ticket.assignee_id.is_(None)).values(assignee_id=user.id)
    ).rowcount
    db.commit()
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(404, "Ticket not found.")
    if not won and ticket.assignee_id != user.id:
        raise HTTPException(409, f"{ticket.assignee.name} already has this ticket.")
    return ticket


@api.post("/tickets/{ticket_id}/close", response_model=TicketDetail)
def close(ticket: Visible, db: Db) -> Ticket:
    ticket.status = Status.CLOSED
    ticket.updated_at = now()
    db.commit()
    return ticket


app.include_router(api)


@app.get("/health")
def health(db: Db) -> dict:
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    if not request.url.path.startswith(("/docs", "/openapi")):
        response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    return response


# The built React app; in development Vite serves it instead.
if (static := Path(os.getenv("STATIC_DIR", "static"))).is_dir():
    app.mount("/", StaticFiles(directory=static, html=True))
