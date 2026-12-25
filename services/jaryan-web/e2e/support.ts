import { type Browser, expect, type Page } from "@playwright/test";
import { toLatinDigits } from "@resana/ui/format";
import { violations } from "./axe";

export const CORE = process.env.CORE_URL ?? "http://localhost:8080";
const MAILPIT = process.env.MAILPIT_URL ?? "http://localhost:8030";

/** Core localizes the plain-text message to the language chosen at sign-up. */
export function verificationCode(text: unknown): string {
  if (typeof text !== "string") return "";
  return /(?<![\p{L}\p{N}_])\d{6}(?![\p{L}\p{N}_])/u.exec(toLatinDigits(text))?.[0] ?? "";
}

/** The six-digit code Core mailed to an address. */
async function mailedCode(address: string): Promise<string> {
  let code = "";
  await expect
    .poll(
      async () => {
        const found = await fetch(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(`to:${address}`)}`).then((r) => r.json());
        const id = found.messages?.[0]?.ID;
        if (!id) return "";
        const mail = await fetch(`${MAILPIT}/api/v1/message/${id}`).then((r) => r.json());
        code = verificationCode(mail.Text);
        return code;
      },
      { timeout: 20_000 },
    )
    .toMatch(/^\d{6}$/);
  return code;
}

/** The code Jaryan mailed to a mailbox of a source's domain. */
export async function mailedClaimCode(address: string): Promise<string> {
  let code = "";
  await expect
    .poll(
      async () => {
        const found = await fetch(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(`to:${address}`)}`).then((r) => r.json());
        const id = found.messages?.[0]?.ID;
        if (!id) return "";
        const mail = await fetch(`${MAILPIT}/api/v1/message/${id}`).then((r) => r.json());
        code = /\b([0-9A-F]{24})\b/.exec(mail.Text ?? "")?.[1] ?? "";
        return code;
      },
      { timeout: 20_000 },
    )
    .not.toBe("");
  return code;
}

/** Somebody who has an account on Core already. */
export async function signedIn(browser: Browser, name: string, path: string, email: string, password: string): Promise<Page> {
  const context = await browser.newContext({ locale: "fa-IR", timezoneId: "Asia/Tehran", viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  page.on("pageerror", (error) => faults.push(`${name}: script error ${error.message}`));
  await page.goto(`/api/auth/login?returnTo=${encodeURIComponent(path)}`);
  await page.locator('[name="email"]').first().fill(email);
  if (!(await page.locator('[name="password"]').first().isVisible())) await page.keyboard.press("Enter");
  await page.locator('[name="password"]').first().fill(password);
  await page.keyboard.press("Enter");
  await page.waitForURL(`**${path}`);
  return page;
}

/** Somebody new: signs up on Core from this app's own sign-in link and comes back signed in. */
export async function newPerson(browser: Browser, name: string, path: string): Promise<Page> {
  const context = await browser.newContext({ locale: "fa-IR", timezoneId: "Asia/Tehran", viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  page.on("pageerror", (error) => faults.push(`${name}: script error ${error.message}`));
  const email = `p${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}@resana.test`;
  await page.goto(`/api/auth/login?returnTo=${encodeURIComponent(path)}`);
  await page.locator('a[href^="/signup"]').first().click();
  await page.locator("#name").fill(name);
  await page.locator("#email").fill(email);
  await page.locator("#password").fill(`Synthetic-${Math.random().toString(36).slice(2)}-9!`);
  await page.locator('input[name="accept"]').check();
  await page.locator('form[action="/signup"] button[type="submit"]').click();
  const boxes = page.locator(".code-inputs input");
  await expect(boxes.first()).toBeVisible();
  await boxes.first().click();
  await page.keyboard.type(await mailedCode(email), { delay: 30 });
  await page.waitForURL(`**${path}`);
  return page;
}

/** What was wrong on the pages seen so far; the last test of a journey expects it to be empty. */
export const faults: string[] = [];

/** The page as people get it: a heading, no sideways scrolling, no accessibility violation; a picture when SHOTS is set. */
export async function look(page: Page, name: string) {
  await expect(page.locator("h1").first()).toBeVisible();
  await page.waitForTimeout(250); // entry transitions change contrast while they run
  for (const violation of await violations(page)) faults.push(`${name}: ${violation}`);
  const wide = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  if (wide > 0) faults.push(`${name}: scrolls sideways by ${wide}px`);
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/${name}.png` });
}

/** Presses the submit button of the form that holds a field. Next keeps the page before this one in the document, hidden. */
export const submit = (page: Page, field: string) =>
  page.locator("form", { has: page.locator(`[name="${field}"]`) }).filter({ visible: true }).locator('button[type="submit"]').last().click();
