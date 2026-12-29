import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { App } from "./App";

const ada = { id: 1, name: "Ada", role: "customer", email: "ada@example.com" };
const sam = { id: 2, name: "Sam", role: "staff", email: "sam@desk.example.com" };
const ticket = { id: 7, subject: "Broken zip", status: "open", created_at: "2026-12-29T10:00:00Z", updated_at: "2026-12-29T10:00:00Z", customer: ada, assignee: null };
const detail = { ...ticket, messages: [{ id: 1, body: "<b>help</b>", created_at: ticket.created_at, author: ada }] };

type Answer = [status: number, body: unknown];

/** Answers by "METHOD /path"; an unexpected request fails the test loudly. */
function server(answers: Record<string, Answer>) {
  const calls: string[] = [];
  vi.stubGlobal("fetch", async (url: string, init: RequestInit) => {
    const key = `${init.method} ${url.replace("/api", "")}`;
    calls.push(key);
    const answer = answers[key];
    if (!answer) throw new Error(`unexpected request: ${key}`);
    return new Response(answer[0] === 204 ? null : JSON.stringify(answer[1]), { status: answer[0] });
  });
  return calls;
}

beforeEach(() => {
  location.hash = "";
});

const user = userEvent.setup();

it("asks for a login and shows the server's reason when it is refused", async () => {
  server({ "GET /me": [401, { detail: "Please log in." }], "POST /login": [401, { detail: "Wrong e-mail or password." }] });
  render(<App />);
  await user.type(await screen.findByLabelText("E-mail"), "ada@example.com");
  await user.type(screen.getByLabelText("Password"), "nope");
  await user.click(screen.getByRole("button", { name: "Log in" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Wrong e-mail or password.");
  expect(screen.getByLabelText("E-mail")).toHaveValue("ada@example.com");
});

it("shows staff the open queue and no form for new tickets", async () => {
  const calls = server({ "GET /me": [200, sam], "GET /tickets?status=open": [200, [ticket]] });
  render(<App />);
  expect(await screen.findByRole("link", { name: "Broken zip" })).toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "New ticket" })).not.toBeInTheDocument();
  expect(calls).toContain("GET /tickets?status=open");
});

it("shows messages as text, and customers no button to take a ticket", async () => {
  location.hash = "#/7";
  server({ "GET /me": [200, ada], "GET /tickets/7": [200, detail] });
  render(<App />);
  expect(await screen.findByText("<b>help</b>")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Take this ticket" })).not.toBeInTheDocument();
});

it("keeps the typed message when sending fails", async () => {
  location.hash = "#/7";
  server({ "GET /me": [200, ada], "GET /tickets/7": [200, detail], "POST /tickets/7/messages": [500, {}] });
  render(<App />);
  await user.type(await screen.findByLabelText("Your message"), "a long story");
  await user.click(screen.getByRole("button", { name: "Send" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Something went wrong");
  expect(screen.getByLabelText("Your message")).toHaveValue("a long story");
});

it("goes back to the login when the session has ended", async () => {
  location.hash = "#/7";
  server({ "GET /me": [200, ada], "GET /tickets/7": [200, detail], "POST /tickets/7/close": [401, { detail: "Please log in." }] });
  render(<App />);
  await user.click(await screen.findByRole("button", { name: "Close ticket" }));
  expect(await screen.findByRole("heading", { name: "Log in" })).toBeInTheDocument();
});
