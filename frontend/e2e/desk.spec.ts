/** The whole application: real browser, server and database. Staff accounts come from the environment. */
import { randomUUID } from "node:crypto";
import { type Browser, expect, type Page, test } from "@playwright/test";

const run = Date.now().toString(36); // new names each run, so the database needs no reset
const PASSWORD = randomUUID();

async function register(browser: Browser, name: string): Promise<Page> {
  const page = await (await browser.newContext()).newPage();
  await page.goto("/");
  await page.getByRole("button", { name: "I am new here" }).click();
  await page.getByLabel("Name").fill(name);
  await page.getByLabel("E-mail").fill(`${name}-${run}@example.com`.toLowerCase());
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "My tickets" })).toBeVisible();
  return page;
}

async function staff(browser: Browser): Promise<Page> {
  const page = await (await browser.newContext()).newPage();
  await page.goto("/");
  await page.getByLabel("E-mail").fill(process.env.STAFF_EMAIL!);
  await page.getByLabel("Password").fill(process.env.STAFF_PASSWORD!);
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByRole("heading", { name: "Queue" })).toBeVisible();
  return page;
}

async function openTicket(page: Page, subject: string) {
  await page.getByLabel("Subject").fill(subject);
  await page.getByLabel("What happened?").fill("The zip came off on the first day.");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByRole("heading", { name: subject })).toBeVisible();
}

test("a ticket goes from the customer to staff and back", async ({ browser }) => {
  const subject = `Broken zip ${run}`;
  const ada = await register(browser, "Ada");
  await openTicket(ada, subject);

  const sam = await staff(browser);
  await sam.getByRole("link", { name: subject }).click();
  await sam.getByRole("button", { name: "Take this ticket" }).click();
  await sam.getByLabel("Your message").fill("Sorry! A new one is on its way.");
  await sam.getByRole("button", { name: "Send" }).click();
  await expect(sam.getByText("Waiting for the customer")).toBeVisible();

  await ada.reload();
  await expect(ada.getByText("A new one is on its way.")).toBeVisible();
  await ada.getByRole("button", { name: "Close ticket" }).click();
  await expect(ada.getByText("Closed", { exact: true })).toBeVisible();
});

test("a link to someone else's ticket opens nothing", async ({ browser }) => {
  const ada = await register(browser, "Ada2");
  await openTicket(ada, `Private ${run}`);
  const bob = await register(browser, "Bob");
  await bob.goto(ada.url());
  await bob.reload();
  await expect(bob.getByRole("alert")).toContainText("Ticket not found.");
  await expect(bob.getByText(`Private ${run}`)).toHaveCount(0);
});

test("after logging out, the back button shows no ticket", async ({ browser }) => {
  const ada = await register(browser, "Ada3");
  await openTicket(ada, `Mine ${run}`);
  await ada.getByRole("button", { name: "Log out" }).click();
  await expect(ada.getByRole("heading", { name: "Log in" })).toBeVisible();
  await ada.goBack();
  await expect(ada.getByRole("heading", { name: "Log in" })).toBeVisible();
  await expect(ada.getByText(`Mine ${run}`)).toHaveCount(0);
});
