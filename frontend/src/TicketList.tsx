import { type FormEvent, useEffect, useState } from "react";
import { call, type Me, type Status, type Ticket, type TicketDetail } from "./api";

export const STATUS_TEXT: Record<Status, string> = {
  open: "Waiting for support",
  answered: "Waiting for the customer",
  closed: "Closed",
};

interface Props {
  me: Me;
  onOpen: (id: number) => void;
  onError: (e: unknown) => void;
}

export function TicketList({ me, onOpen, onError }: Props) {
  const staff = me.role === "staff";
  const [status, setStatus] = useState<Status | "">(staff ? "open" : "");
  const [tickets, setTickets] = useState<Ticket[]>();

  useEffect(() => {
    let current = true; // a slow answer for the previous filter must not overwrite this one
    call<Ticket[]>("GET", `/tickets${status && `?status=${status}`}`)
      .then((list) => current && setTickets(list))
      .catch((e) => current && onError(e));
    return () => {
      current = false;
    };
  }, [status, onError]);

  return (
    <>
      <h1>{staff ? "Queue" : "My tickets"}</h1>
      <label className="filter">
        Show{" "}
        <select value={status} onChange={(e) => setStatus(e.target.value as Status | "")}>
          <option value="">All</option>
          {Object.entries(STATUS_TEXT).map(([value, text]) => (
            <option key={value} value={value}>
              {text}
            </option>
          ))}
        </select>
      </label>
      {tickets?.length === 0 && <p className="card">No tickets here.</p>}
      <ul className="tickets">
        {tickets?.map((t) => (
          <li key={t.id}>
            <a href={`#/${t.id}`}>{t.subject}</a>
            <span className={`status ${t.status}`}>{STATUS_TEXT[t.status]}</span>
            <small>
              {staff && `${t.customer.name} · `}
              {t.assignee ? `with ${t.assignee.name}` : "not taken yet"}
            </small>
          </li>
        ))}
      </ul>
      {!staff && <NewTicket onOpen={onOpen} onError={onError} />}
    </>
  );
}

function NewTicket({ onOpen, onError }: Omit<Props, "me">) {
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    setBusy(true);
    try {
      onOpen((await call<TicketDetail>("POST", "/tickets", fields)).id);
    } catch (e) {
      onError(e);
      setBusy(false);
    }
  }

  return (
    <form className="card" onSubmit={submit}>
      <h2>New ticket</h2>
      <label>
        Subject
        <input name="subject" required maxLength={120} />
      </label>
      <label>
        What happened?
        <textarea name="body" required maxLength={5000} rows={4} />
      </label>
      <button className="main" disabled={busy}>
        Send
      </button>
    </form>
  );
}
