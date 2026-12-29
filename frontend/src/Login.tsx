import { type FormEvent, useState } from "react";
import { call, type Me } from "./api";

export function Login({ onDone }: { onDone: (me: Me) => void }) {
  const [isNew, setIsNew] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    setBusy(true);
    setError("");
    try {
      onDone(await call<Me>("POST", isNew ? "/register" : "/login", fields));
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <form className="card narrow" onSubmit={submit}>
      <h1>{isNew ? "Create an account" : "Log in"}</h1>
      {isNew && (
        <label>
          Name
          <input name="name" autoComplete="name" required maxLength={80} />
        </label>
      )}
      <label>
        E-mail
        <input name="email" type="email" autoComplete="email" required />
      </label>
      <label>
        Password
        <input
          name="password"
          type="password"
          autoComplete={isNew ? "new-password" : "current-password"}
          required
          minLength={isNew ? 10 : undefined}
        />
        {isNew && <small>At least 10 characters</small>}
      </label>
      {error && <p role="alert">{error}</p>}
      <button className="main" disabled={busy}>
        {isNew ? "Create account" : "Log in"}
      </button>
      <button
        type="button"
        className="link"
        onClick={() => {
          setIsNew(!isNew);
          setError("");
        }}
      >
        {isNew ? "I already have an account" : "I am new here"}
      </button>
    </form>
  );
}
