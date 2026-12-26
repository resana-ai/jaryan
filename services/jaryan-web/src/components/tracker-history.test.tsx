import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import type { components } from "@/lib/api/schema";
import { MESSAGES, renderUI, translator } from "@/test/intl";
import { NotForMe } from "./not-for-me";
import { OwnFieldInput } from "./own-field";
import { ReminderForm, ReminderList } from "./reminders";
import { TrackerReport } from "./report";

const calls = vi.hoisted(() => ({
  createReminder: vi.fn(), moveReminder: vi.fn(), deleteReminder: vi.fn(),
  dismissJob: vi.fn(), undismissJob: vi.fn(), get: vi.fn(), locale: "en" as "en" | "fa",
}));
vi.mock("@/lib/mutations", () => calls);
vi.mock("@/lib/api/client", () => ({ api: async () => ({ GET: calls.get }) }));
vi.mock("@/i18n/navigation", () => ({ Link: "a" }));
vi.mock("next-intl/server", () => ({
  getLocale: async () => calls.locale,
  getTranslations: async (ns: string) => translator(ns, calls.locale),
}));

beforeEach(() => {
  vi.clearAllMocks();
  for (const run of [calls.dismissJob, calls.undismissJob, calls.deleteReminder]) run.mockResolvedValue({ ok: true });
});

it.each(["fa", "en"] as const)("shows verified counts, source, resume and week tables in %s", async (locale) => {
  const t = MESSAGES[locale].report;
  calls.locale = locale;
  const total = { applied: 6, replied: 4, interviews: 2, offers: 1 };
  calls.get.mockResolvedValueOnce({ data: { total,
    by_source: [{ ...total, name: "Studio Book" }],
    by_resume: [{ ...total, name: null }],
    by_week: [{ ...total, name: "2026-12-26" }],
  }, response: new Response() });
  renderUI(await TrackerReport(), locale);
  expect(calls.get).toHaveBeenCalledExactlyOnceWith("/v1/me/tracker-report");
  const source = within(screen.getByRole("table", { name: t.by.source }));
  expect(source.getByText("Studio Book")).toBeVisible();
  const digits = locale === "fa" ? ["۶", "۴", "۲", "۱"] : ["6", "4", "2", "1"];
  for (const digit of digits) expect(source.getByText(digit)).toBeVisible();
  expect(screen.getByText(t.unknown.resume)).toBeVisible();
  expect(screen.getByRole("table", { name: t.by.week })).toBeVisible();
  expect(screen.getByText(t.resumeHint)).toBeVisible();
});

it("does not infer a conversion funnel when the person has made no applications", async () => {
  calls.locale = "en";
  calls.get.mockResolvedValueOnce({ data: { total: { applied: 0 } }, response: new Response() });
  renderUI(await TrackerReport(), "en");
  expect(screen.getByText(MESSAGES.en.report.emptyTitle)).toBeVisible();
  expect(screen.queryByRole("table")).toBeNull();
});

it("keeps the optional dismissal private to a job and can undo it", async () => {
  const user = userEvent.setup();
  const t = MESSAGES.en.notForMe;
  const first = renderUI(<NotForMe id="job-5" dismissed={false} />, "en");
  expect(calls.dismissJob).not.toHaveBeenCalled();
  await user.click(screen.getByText(t.title));
  await user.selectOptions(screen.getByRole("combobox", { name: t.why }), "pay");
  await user.click(screen.getByRole("button", { name: t.send }));
  await waitFor(() => expect(calls.dismissJob).toHaveBeenCalledOnce());
  expect(Object.fromEntries(calls.dismissJob.mock.calls[0]![0])).toMatchObject({ id: "job-5", reason: "pay" });
  first.unmount();
  renderUI(<NotForMe id="job-5" dismissed />, "en");
  await user.click(screen.getByRole("button", { name: t.undo }));
  await waitFor(() => expect(calls.undismissJob).toHaveBeenCalledOnce());
  expect(calls.undismissJob.mock.calls[0]![0].get("id")).toBe("job-5");
});

it("keeps number hints separate from the text, link and choice fields on a card", () => {
  const { container } = renderUI(<form>
    <OwnFieldInput field={{ key: "rate", kind: "number", name: "Hourly rate" }} value="۳۰۰" />
    <OwnFieldInput field={{ key: "address", kind: "link", name: "Listing" }} value="https://example.test" />
    <OwnFieldInput field={{ key: "priority", kind: "choice", name: "Priority", options: ["A", "B"] }} value="B" />
    <OwnFieldInput field={{ key: "extra", kind: "choice", name: "Project" }} value="" />
    <OwnFieldInput field={{ key: "memo", kind: "text", name: "Memo" }} value="Bring examples" />
    <OwnFieldInput field={{ key: "deadline", kind: "date", name: "Due" }} value="2026-12-30" />
  </form>);
  expect(screen.getByLabelText("Hourly rate")).toHaveAttribute("inputmode", "decimal");
  expect(screen.getByLabelText("Listing")).toHaveAttribute("type", "url");
  expect(screen.getByLabelText("Listing")).toHaveAttribute("dir", "ltr");
  expect(screen.getByLabelText("Project")).toHaveValue("");
  const data = new FormData(container.querySelector("form")!);
  expect(Object.fromEntries(data)).toMatchObject({
    "extra.rate": "۳۰۰", "number.rate": "1", "extra.priority": "B", "extra.memo": "Bring examples",
    "extra.deadline": "2026-12-30",
  });
  expect(data.has("number.memo")).toBe(false);
});

const when = "2026-12-30T08:00:00Z";
const reminder: components["schemas"]["ReminderResponse"] = {
  id: "reminder-1", tracker_item_id: "card-4", reminder_type: "custom", title: "Follow up with the studio",
  message: "Ask about references", scheduled_at: when, timezone: "Asia/Tehran", channel: "in_app",
  status: "scheduled", sent_at: null, created_at: when,
};

it("links the correct reminder to a card and cancels deletion with Escape", async () => {
  const t = MESSAGES.en.reminders;
  const user = userEvent.setup();
  const completed = { ...reminder, id: "reminder-2", status: "sent" as const, title: "Interview", message: null,
    tracker_item_id: null, sent_at: when };
  const { container } = renderUI(<ReminderList links items={[reminder, completed]} />, "en");
  expect(screen.getByRole("link", { name: reminder.title })).toHaveAttribute("href", "/tracker/card-4");
  expect(screen.queryByRole("link", { name: completed.title })).toBeNull();
  expect(container.querySelectorAll("details")).toHaveLength(1);
  const trigger = screen.getByRole("button", { name: t.delete + ": " + reminder.title });
  await user.click(trigger);
  await screen.findByRole("alertdialog");
  await user.keyboard("{Escape}");
  await waitFor(() => expect(trigger).toHaveFocus());
  expect(calls.deleteReminder).not.toHaveBeenCalled();
  await user.click(trigger);
  await user.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: t.delete }));
  await waitFor(() => expect(calls.deleteReminder).toHaveBeenCalledOnce());
  expect(calls.deleteReminder.mock.calls[0]![0].get("id")).toBe(reminder.id);
});

it("requires a title for a standalone reminder, and includes the card id for a linked one", () => {
  const solo = renderUI(<ReminderForm />, "en");
  expect(solo.container.querySelector('[name="title"]')).toBeRequired();
  expect(solo.container.querySelector('[name="card"]')).toBeNull();
  solo.unmount();
  const linked = renderUI(<ReminderForm card="c1" />, "en");
  expect(linked.container.querySelector('[name="title"]')).not.toBeRequired();
  expect(linked.container.querySelector('[name="card"]')).toHaveValue("c1");
  expect(screen.getAllByRole("option").map((option) => option.getAttribute("value"))).toEqual(["in_app", "email"]);
});
