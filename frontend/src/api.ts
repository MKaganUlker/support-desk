export type Role = "customer" | "staff";
export type Status = "open" | "answered" | "closed";

export interface Person {
  id: number;
  name: string;
  role: Role;
}

export interface Me extends Person {
  email: string;
}

export interface Message {
  id: number;
  body: string;
  created_at: string;
  author: Person;
}

export interface Ticket {
  id: number;
  subject: string;
  status: Status;
  created_at: string;
  updated_at: string;
  customer: Person;
  assignee: Person | null;
}

export interface TicketDetail extends Ticket {
  messages: Message[];
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

/** FastAPI sends a sentence for its own errors and a list for invalid fields. */
function explain(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((d) => `${String(d.loc?.at(-1) ?? "input")}: ${d.msg}`).join(". ");
  }
  return "Something went wrong. Please try again.";
}

export async function call<T>(method: "GET" | "POST", path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: { "content-type": "application/json", "x-requested-with": "support-desk" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "No connection to the server.");
  }
  const data = response.status === 204 ? undefined : await response.json().catch(() => undefined);
  if (!response.ok) throw new ApiError(response.status, explain(data?.detail));
  return data as T;
}
