import { UIProvider } from "@resana/ui/provider";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";
import CardPage from "@/app/[locale]/(app)/tracker/[id]/page";
import { MESSAGES, translator } from "@/test/intl";

const fixture = vi.hoisted(() => ({ get: vi.fn(), locale: "en" as "en" | "fa" }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
vi.mock("next-intl/server", () => ({
  getLocale: async () => fixture.locale,
  setRequestLocale: vi.fn(),
  getTranslations: async (ns: string) => translator(ns, fixture.locale),
}));
vi.mock("@/i18n/navigation", () => ({ Link: "a", redirect: vi.fn() }));
vi.mock("@/lib/session", () => ({ getMe: vi.fn() }));
vi.mock("@/lib/api/client", () => ({ api: async () => ({ GET: fixture.get }) }));
vi.mock("@/components/advice", () => ({ NextSteps: () => null }));
vi.mock("@/components/intro", () => ({ Head: () => null }));
vi.mock("@/components/card-files", () => ({ CardFiles: () => null }));
vi.mock("@/components/reminders", () => ({ ReminderForm: () => null, ReminderList: () => null }));
vi.mock("@/components/outside", () => ({ CardHelp: () => null, CardHistory: () => null, CardNews: () => null, getFacts: async () => [] }));

const card = {
  id: "10000000-0000-4000-8000-000000000001", version: 1, title: "Designer",
  company_name: "Studio", contact_name: "Robin", contact_email: "robin@example.test",
  tags: [], stage: "interview", lane: null, applied_at: null, extra: {}, notes: "",
};
const board = { lanes: [{ key: "interview", name: "Interview", stage: "interview" }], fields: [] };

describe.each(["en", "fa"] as const)("follow-up draft after refreshing the tracker in %s", (locale) => {
  const messages = MESSAGES[locale];
  const t = messages.followUp;
  const text = locale === "en" ? "Could we talk on Monday?" : "دوشنبه فرصت گفت‌وگو دارید؟";
  const editor = () => screen.getByRole<HTMLTextAreaElement>("textbox", { name: t.text });
  const mail = () => screen.queryByRole("link", { name: t.mail });

  // Render a fresh server result into the same client tree, as after saving a card.
  async function page(changes: Partial<typeof card> = {}) {
    fixture.locale = locale;
    const current = { ...card, ...changes };
    fixture.get.mockImplementation(async (path: string) => ({
      response: { ok: true, status: 200 },
      data: path.endsWith("/pipeline") ? board : path.endsWith("/reminders") ? { items: [] } : current,
    }));
    const ui = await CardPage({
      params: Promise.resolve({ locale, id: current.id }),
      searchParams: Promise.resolve({ write: "follow-up" }),
    });
    return (
      <NextIntlClientProvider locale={locale} messages={messages} timeZone="Asia/Tehran">
        <UIProvider locale={locale}>{ui}</UIProvider>
      </NextIntlClientProvider>
    );
  }

  it("keeps my text across an unrelated note save and isolates the next card", async () => {
    const view = render(await page());
    fireEvent.change(editor(), { target: { value: text } });
    view.rerender(await page({ version: 2, notes: "Prepare a portfolio" }));
    expect(editor()).toHaveValue(text);
    expect(mail()?.getAttribute("href")).toContain(encodeURIComponent(text));
    view.rerender(await page({ version: 2, id: "10000000-0000-4000-8000-000000000002" }));
    expect(editor()).not.toHaveValue(text);
    expect(mail()?.getAttribute("href")).not.toContain(encodeURIComponent(text));
  });

  it("requires a choice before using edited wording with a new address", async () => {
    const user = userEvent.setup();
    const view = render(await page());
    fireEvent.change(editor(), { target: { value: text } });
    view.rerender(await page({ version: 2, contact_email: "studio@example.test" }));
    expect(editor()).toHaveValue(text);
    expect(mail()).toBeNull();
    const warning = screen.getByRole("alert");
    expect(warning).toHaveTextContent("studio@example.test");
    await user.click(screen.getByRole("button", { name: t.keepDraft }));
    expect(editor()).toHaveValue(text);
    const href = mail()?.getAttribute("href");
    expect(href).toContain(encodeURIComponent("studio@example.test"));
    expect(href).toContain(encodeURIComponent(text));
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("refreshes untouched wording and replaces edited text only when requested", async () => {
    const user = userEvent.setup();
    const view = render(await page());
    view.rerender(await page({ version: 2, title: "Editor" }));
    expect(editor().value).toContain("Editor");
    fireEvent.change(editor(), { target: { value: text } });
    view.rerender(await page({ version: 3, contact_name: "Sam", title: "Analyst" }));
    expect(editor()).toHaveValue(text);
    expect(mail()).toBeNull();
    await user.click(screen.getByRole("button", { name: t.newDraft }));
    expect(editor().value).toContain("Analyst");
    expect(editor().value).toContain("Sam");
    expect(mail()?.getAttribute("href")).not.toContain(encodeURIComponent(text));
  });
});
