# support-desk

[![ci](https://github.com/MKaganUlker/support-desk/actions/workflows/ci.yml/badge.svg)](https://github.com/MKaganUlker/support-desk/actions/workflows/ci.yml)

A small help desk: customers open tickets, staff take and answer them. Two roles, real sessions and one screen that
has to stay correct while several people click at once. **React + TypeScript**, **FastAPI**, **PostgreSQL**.

<img src="docs/demo.gif" width="640" alt="A customer opens a ticket; a staff member takes and answers it; the customer reads the answer and closes it">

```mermaid
flowchart LR
    C([Customer]) --> W[React app]
    S([Staff]) --> W
    W -->|cookie + header| A[FastAPI]
    A --> P{Who is asking?}
    P -->|own tickets, or staff| D[(PostgreSQL)]
    P -->|anyone else| N[404]
```

## Decisions worth reading

| Question | Answer | Test |
|---|---|---|
| What if the database leaks? | Passwords are Argon2id hashes. Session tokens are stored hashed too, so a copied table logs nobody in | `test_the_database_holds_neither_...` |
| Can a script on the page steal the login? | The cookie is HttpOnly, and a Content-Security-Policy allows only the app's own scripts | `test_the_cookie_is_hidden_from_scripts` |
| Does "log out" really end it? | Yes, the session is deleted on the server. That is why this uses sessions and not a JWT | `test_logout_ends_the_session_on_the_server` |
| Can another website act for a logged-in user? | SameSite cookie, plus a header that a foreign form cannot send | `test_another_site_cannot_use_the_cookie` |
| Can passwords be guessed? | Five failures lock the e-mail for 15 minutes | `test_guessing_is_stopped_...` |
| Can I find out which e-mails exist at login? | A wrong e-mail and a wrong password give the same answer and take the same work | `test_wrong_email_and_wrong_password_look_the_same` |
| Can a customer read another ticket by changing the number? | No, and the answer is the same as for a missing ticket | `test_someone_elses_ticket_looks_missing` |
| Can someone register as staff? | No. Staff accounts are created on the server | `test_nobody_can_register_as_staff` |
| Two people take the same ticket at once? | The check and the write are one `UPDATE`, so one wins and the others get a 409 | `test_of_many_clicks_at_once_exactly_one_wins` |

## Tests

- **Backend:** pytest against PostgreSQL in CI (SQLite locally), including eight people claiming one ticket at the same time
- **Frontend:** Vitest and Testing Library, for example that a message stays in the box when sending fails
- **End to end:** Playwright drives the Docker Compose stack as two users in two browser sessions

## Run

```bash
export DB_PASSWORD=$(openssl rand -hex 16)
export SECURE_COOKIE=false        # only for http://localhost
docker compose up -d --build
docker compose exec app python -m app.staff sam@desk.example.com Sam    # prints a password once
```

Then open http://localhost:8000 and register as a customer.

<details>
<summary>Development without Docker</summary>

```bash
cd backend && pip install -r requirements-dev.txt && pytest
export DATABASE_URL=sqlite:///dev.db SECURE_COOKIE=false
alembic upgrade head && uvicorn app.main:app --reload

cd frontend && npm install && npm run dev        # http://localhost:5173
```

</details>

## Limits

- No e-mail, so no address check and no password reset. Registering also reveals whether an e-mail already has an account.
- The lock counts per e-mail, not per address: a stranger can keep someone locked out by guessing on purpose.
- Lists stop at 100 tickets and new messages appear after a reload.
- A project to learn and show with; it has no real users.

## How it was built

Written with AI coding agents (Claude Code).
