import { type FormEvent, useEffect, useState } from "react";
import { call, type Me, type TicketDetail } from "./api";
import { STATUS_TEXT } from "./TicketList";

interface Props {
  id: number;
  me: Me;
  onBack: () => void;
  onError: (e: unknown) => void;
}

export function TicketView({ id, me, onBack, onError }: Props) {
  const [ticket, setTicket] = useState<TicketDetail>();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    call<TicketDetail>("GET", `/tickets/${id}`)
      .then(setTicket)
      .catch((e) => {
        onError(e);
        onBack();
      });
  }, [id]);

  async function act(path: string, body?: unknown): Promise<boolean> {
    setBusy(true);
    try {
      setTicket(await call<TicketDetail>("POST", `/tickets/${id}/${path}`, body));
      return true;
    } catch (e) {
      onError(e);
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function send(event: FormEvent) {
    event.preventDefault();
    if (await act("messages", { body: text })) setText(""); // a failed message stays in the box
  }

  if (!ticket) return <p>Loading…</p>;
  return (
    <>
      <button className="link" onClick={onBack}>
        ← All tickets
      </button>
      <h1>{ticket.subject}</h1>
      <p>
        <span className={`status ${ticket.status}`}>{STATUS_TEXT[ticket.status]}</span>{" "}
        {ticket.assignee ? `with ${ticket.assignee.name}` : "not taken yet"}
      </p>
      <ol className="messages">
        {ticket.messages.map((m) => (
          <li key={m.id} className={m.author.id === me.id ? "mine" : ""}>
            <small>
              {m.author.name} · {new Date(m.created_at).toLocaleString()}
            </small>
            <p>{m.body}</p>
          </li>
        ))}
      </ol>
      <form className="card" onSubmit={send}>
        <label>
          {ticket.status === "closed" ? "Write again to reopen the ticket" : "Your message"}
          <textarea value={text} onChange={(e) => setText(e.target.value)} required maxLength={5000} rows={3} />
        </label>
        <div className="actions">
          <button className="main" disabled={busy}>
            Send
          </button>
          {me.role === "staff" && !ticket.assignee && (
            <button type="button" disabled={busy} onClick={() => act("claim")}>
              Take this ticket
            </button>
          )}
          {ticket.status !== "closed" && (
            <button type="button" disabled={busy} onClick={() => act("close")}>
              Close ticket
            </button>
          )}
        </div>
      </form>
    </>
  );
}
