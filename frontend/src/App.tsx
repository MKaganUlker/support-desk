import { useCallback, useEffect, useState } from "react";
import { ApiError, call, type Me } from "./api";
import { Login } from "./Login";
import { TicketList } from "./TicketList";
import { TicketView } from "./TicketView";

/** The open ticket lives in the address (#/12), so the back button and links work. */
function useOpenTicket(): [number | null, (id: number | null) => void] {
  const read = () => Number(/^#\/(\d+)$/.exec(location.hash)?.[1]) || null;
  const [id, setId] = useState(read);
  useEffect(() => {
    const onChange = () => setId(read());
    addEventListener("hashchange", onChange);
    return () => removeEventListener("hashchange", onChange);
  }, []);
  return [id, (next) => (location.hash = next ? `/${next}` : "/")];
}

export function App() {
  const [me, setMe] = useState<Me | null | undefined>(undefined); // undefined: not known yet
  const [error, setError] = useState("");
  const [ticket, openTicket] = useOpenTicket();

  useEffect(() => {
    call<Me>("GET", "/me")
      .then(setMe)
      .catch((e: ApiError) => {
        setMe(null);
        if (e.status !== 401) setError(e.message);
      });
  }, []);

  /** Every screen reports its errors here. A session that ended leads back to the login. */
  const onError = useCallback((e: unknown) => {
    if (e instanceof ApiError && e.status === 401) setMe(null);
    setError(e instanceof Error ? e.message : "Something went wrong.");
  }, []);

  async function logout() {
    await call("POST", "/logout").catch(onError);
    openTicket(null);
    setMe(null);
  }

  if (me === undefined) return <p className="page">Loading…</p>;
  return (
    <>
      <header>
        <strong>Support desk</strong>
        {me && (
          <span>
            {me.name}
            {me.role === "staff" && " (staff)"} <button onClick={logout}>Log out</button>
          </span>
        )}
      </header>
      <main className="page">
        {error && (
          <p role="alert">
            {error} <button onClick={() => setError("")}>Dismiss</button>
          </p>
        )}
        {!me ? (
          <Login
            onDone={(user) => {
              setError("");
              setMe(user);
            }}
          />
        ) : ticket ? (
          <TicketView key={ticket} id={ticket} me={me} onError={onError} onBack={() => openTicket(null)} />
        ) : (
          <TicketList me={me} onError={onError} onOpen={openTicket} />
        )}
      </main>
    </>
  );
}
