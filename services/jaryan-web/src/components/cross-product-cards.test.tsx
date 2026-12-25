import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import type { components } from "@/lib/api/schema";
import { MESSAGES, renderUI, translator } from "@/test/intl";
import { NextSteps } from "./advice";
import { CalendarButton, CardHelp, CardHistory, CardNews, OutsideNews } from "./outside";
import { CardCalendar, CardList } from "./tracker-views";

const fixture = vi.hoisted(() => ({
  locale: "en" as "en" | "fa",
  get: vi.fn(), meeting: vi.fn(), linkMeeting: vi.fn(), compareOffer: vi.fn(), hideAdvice: vi.fn(), sibling: vi.fn(),
}));
vi.mock("next/server", () => ({ connection: async () => {} }));
vi.mock("next-intl/server", () => ({
  getLocale: async () => fixture.locale, getTranslations: async (ns: string) => translator(ns, fixture.locale),
}));
vi.mock("@/lib/mutations", () => fixture);
vi.mock("@/lib/api/client", () => ({ api: async () => ({ GET: fixture.get }) }));
vi.mock("@/lib/vaght", () => ({ getMeetings: fixture.meeting, siblingAddress: fixture.sibling }));
vi.mock("@/i18n/navigation", () => ({ Link: "a" }));
type Fact = components["schemas"]["Fact"];
type Card = components["schemas"]["TrackerItemResponse"];

const date = "2026-06-24T14:00:00Z";
function card(change: Partial<Card> = {}): Card {
  return {
    id: "press", job_id: null, external_url: null, stage: "saved", title: "Confidential Desk", company_name: "Local publisher",
    lane: null, extra: {}, applied_at: null, interview_at: null, next_action_at: null, notes: "Private notes", tags: [],
    contact_name: "Private contact", contact_email: null, contact_phone: null, resume_version: null, origin: "manual",
    read_only: false, archived_at: null, version: 1, created_at: date, updated_at: date, ...change,
  };
}
function fact(product: Fact["product"], state: Fact["state"], changes: Partial<Fact> = {}): Fact {
  return {
    product, state, ref_id: "ref_" + state, tracker_item_id: "press", starts_at: null, minutes: null,
    happened_at: date, received_at: date, ...changes,
  };
}
const rows = (data: unknown) => ({ data, response: new Response() });
const t = MESSAGES.en.outside;
beforeEach(() => {
  vi.resetAllMocks();
  fixture.locale = "en";
  fixture.compareOffer.mockResolvedValue({ ok: true });
  fixture.hideAdvice.mockResolvedValue({ ok: true });
  fixture.sibling.mockImplementation(async (product: string, path: string) =>
    "https://" + product + ".example.test" + (fixture.locale === "en" ? "/en" : "") + path);
});

it("offers exact follow-up, interview and posting destinations without acting for the applicant", async () => {
  fixture.get.mockResolvedValueOnce(rows([
    { kind: "no_answer", key: "silence_1", title: "Desk", at: date, card_id: "draft" },
    { kind: "interview_soon", key: "soon_2", title: "Press", at: date, card_id: "session" },
    { kind: "saved_waits", key: "saved_3", title: "Publisher", at: date, job_id: "entry" },
  ]));
  const labels = MESSAGES.en.advice;
  renderUI((await NextSteps({}))!, "en");
  expect(screen.getByRole("link", { name: labels.go.no_answer })).toHaveAttribute("href", "/tracker/draft?write=follow-up#follow-up");
  expect(screen.getByRole("link", { name: labels.go.interview_soon })).toHaveAttribute("href", "/tracker/session#help");
  expect(screen.getByRole("link", { name: labels.go.saved_waits })).toHaveAttribute("href", "/jobs/entry");
  expect(fixture.get).toHaveBeenCalledOnce();
  expect(fixture.hideAdvice).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: labels.hide + ": Press" }));
  await waitFor(() => expect(fixture.hideAdvice).toHaveBeenCalledOnce());
  expect(fixture.hideAdvice.mock.calls[0]![0].get("key")).toBe("soon_2");
  expect(fixture.linkMeeting).not.toHaveBeenCalled();
  expect(fixture.compareOffer).not.toHaveBeenCalled();
});

it.each(["en", "fa"] as const)("passes only a saved search ID to the %s alert review", async (locale) => {
  fixture.locale = locale;
  const id = "0ba0ceef-3210-4072-999d-345f121c4930";
  fixture.get.mockResolvedValueOnce(rows([{ kind: "search_alert", key: "search_alert:" + id, title: "Editorial shortlist" }]));
  renderUI((await NextSteps({}))!, locale);
  expect(screen.getByRole("link", { name: MESSAGES[locale].advice.go.search_alert })).toHaveAttribute("href", "/alerts/new?saved=" + id);
  expect(fixture.get).toHaveBeenCalledOnce();
  expect(fixture.hideAdvice).not.toHaveBeenCalled();
});

it.each(["en", "fa"] as const)("keeps the private card out of %s links and waits for an explicit offer comparison", async (locale) => {
  fixture.locale = locale;
  const current = card({ stage: "offer" });
  const labels = MESSAGES[locale].outside;
  renderUI((await CardHelp({ card: current, facts: [fact("sohbat", "practised", { minutes: 12 })] }))!, locale);
  const links = screen.getAllByRole("link");
  expect(links).toHaveLength(5);
  for (const link of links) {
    const target = new URL(link.getAttribute("href")!);
    expect(target.hostname).toMatch(/\.example\.test$/);
    expect(target.search).toBe("");
    expect(target.pathname.startsWith("/en/")).toBe(locale === "en");
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
  }
  expect(links.map((link) => link.getAttribute("href"))).toEqual([
    "vitrin/tailor", "sohbat/practice", "shafaf/salaries", "separ/cases", "tajrobe/mentors",
  ].map((target) => {
    const [host, path] = target.split("/");
    return "https://" + host + ".example.test" + (locale === "en" ? "/en/" : "/") + path;
  }));
  expect(fixture.compareOffer).not.toHaveBeenCalled();
  expect(screen.getByText(labels.compareBody)).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: labels.compare }));
  await waitFor(() => expect(fixture.compareOffer).toHaveBeenCalledOnce());
  const form = fixture.compareOffer.mock.calls[0]![0] as FormData;
  expect(form.get("id")).toBe(current.id);
  expect([...form.keys()].sort()).toEqual(["_idem", "id"]);
});

it("limits a public handoff to the job id or posting title and removes comparison for read-only offers", async () => {
  const title = "Writer & Reporter";
  const current = card({ origin: "jaryan", job_id: "job_2", title, stage: "offer", read_only: true });
  renderUI((await CardHelp({ card: current, facts: [] }))!, "en");
  expect(fixture.sibling).toHaveBeenCalledWith("vitrin", "/tailor?job=job_2");
  expect(fixture.sibling).toHaveBeenCalledWith("shafaf", "/search?q=Writer%20%26%20Reporter");
  expect(fixture.sibling).toHaveBeenCalledWith("tajrobe", "/mentors?q=Writer%20%26%20Reporter");
  expect(fixture.sibling).not.toHaveBeenCalledWith("separ", "/offers");
  expect(screen.queryByRole("button", { name: t.compare })).toBeNull();
  expect(fixture.compareOffer).not.toHaveBeenCalled();
  fixture.sibling.mockResolvedValue(null);
  expect(await CardHelp({ card: current, facts: [] })).toBeNull();
});

it("requests Vaght data only after enabling that integration and distinguishes outages from an empty list", async () => {
  fixture.get.mockResolvedValueOnce(rows({ items: [] })).mockResolvedValueOnce(rows([{ kind: "vaght_meetings", enabled: false }]));
  expect(await OutsideNews({ cards: [] })).toBeNull();
  expect(fixture.meeting).not.toHaveBeenCalled();
  fixture.get.mockResolvedValueOnce(rows({ items: [] })).mockResolvedValueOnce(rows([{ kind: "vaght_meetings", enabled: true }]));
  fixture.meeting.mockResolvedValue(null);
  renderUI((await OutsideNews({ cards: [card()] }))!, "en");
  expect(fixture.meeting).toHaveBeenCalledOnce();
  expect(screen.getByText(t.vaghtAway)).toBeVisible();
  expect(fixture.linkMeeting).not.toHaveBeenCalled();
});

it("distinguishes a cancelled meeting, an unlinked application and practice without creating cards", async () => {
  fixture.get.mockResolvedValueOnce(rows({ items: [
    fact("vaght", "cancelled"), fact("jooya", "sent", { tracker_item_id: null }),
    fact("sohbat", "practised", { minutes: 14, tracker_item_id: null }),
  ] })).mockResolvedValueOnce(rows([]));
  renderUI((await OutsideNews({ cards: [card()] }))!, "en");
  expect(screen.getByRole("link", { name: "Confidential Desk" })).toHaveAttribute("href", "/tracker/press");
  expect(screen.getByRole("link", { name: t.open })).toHaveAttribute("href", "https://jooya.example.test/en/applications/ref_sent");
  expect(screen.getByRole("link", { name: t.progress })).toHaveAttribute("href", "https://sohbat.example.test/en/practice/progress");
  expect(screen.getByText(/14 minutes/)).toBeVisible();
  expect(fixture.meeting).not.toHaveBeenCalled();
  expect(fixture.linkMeeting).not.toHaveBeenCalled();
});

it("matches interview and résumé events to one tracker card, with meeting links only on a current interview", async () => {
  const unrelated = [fact("core", "offer_off", { tracker_item_id: "another" })];
  expect(await CardNews({ id: "press", facts: unrelated })).toBeNull();
  renderUI((await CardNews({ id: "press", facts: [
    ...unrelated, fact("core", "interview_moved", { starts_at: date }),
    fact("core", "offer", { starts_at: date }), fact("vitrin", "resume_docx"),
  ] }))!, "en");
  expect(screen.queryByText(t.step.offer_off)).toBeNull();
  expect(screen.getByText("DOCX version made")).toBeVisible();
  const meeting = within(screen.getByText(t.step.interview_moved).closest("li")!);
  expect(meeting.getByRole("link", { name: t.practiseThis })).toHaveAttribute("href", "https://sohbat.example.test/en/practice");
  expect(meeting.getByRole("link", { name: t.findMentor })).toHaveAttribute("href", "https://tajrobe.example.test/en/mentors");
  const offer = within(screen.getByText(t.step.offer).closest("li")!);
  expect(offer.getByText(/Answer by/)).toBeVisible();
  expect(offer.queryByRole("link")).toBeNull();
});

it("shows a named lane and a platform update in history without assuming an agent made a manual edit", async () => {
  fixture.get.mockResolvedValueOnce(rows([])).mockResolvedValueOnce(rows([
    { kind: "created", at: date }, { kind: "stage_change", actor: "agent", lane: "Technical review", to_stage: "interview", at: date },
    { kind: "stage_change", actor: "manual", to_stage: "saved", at: date }, { kind: "resume_made", actor: "vitrin", at: date },
  ]));
  expect(await CardHistory({ id: "new" })).toBeNull();
  renderUI((await CardHistory({ id: "press" }))!, "en");
  expect(fixture.get).toHaveBeenLastCalledWith("/v1/me/tracker/{item_id}/history", { params: { path: { item_id: "press" } } });
  const entries = screen.getAllByRole("listitem");
  expect(entries).toHaveLength(4);
  expect(entries[0]).toHaveTextContent(t.actor.user);
  expect(entries[1]).toHaveTextContent("Stage: Technical review");
  expect(entries[1]).toHaveTextContent(t.actor.agent);
  expect(entries[2]).toHaveTextContent(MESSAGES.en.tracker.stage.saved);
  expect(entries[3]).toHaveTextContent(t.kind.resume_made);
  expect(entries[3]).toHaveTextContent(t.actor.vitrin);
});

it("sorts dated cards first without exposing the stored custom link as a list field", async () => {
  const cards = [
    card({ id: "a", title: "First" }),
    card({ id: "b", title: "Second", interview_at: date }),
    card({ id: "c", title: "Third", next_action_at: "2026-06-21T08:00:00Z", extra: { url: "sensitive", pay: "245", topic: "Editing", start: date } }),
  ];
  renderUI(await CardList({ cards, lanes: [{ key: "open", stage: "saved", name: "Shortlist" }], fields: [
    { key: "url", kind: "link", name: "Link" }, { key: "pay", kind: "number", name: "Pay" },
    { key: "topic", kind: "text", name: "Topic" }, { key: "start", kind: "date", name: "Date" },
  ] }), "en");
  expect(screen.getAllByRole("link").map((link) => link.getAttribute("href"))).toEqual(["/tracker/c", "/tracker/b", "/tracker/a"]);
  expect(cards.map((item) => item.id)).toEqual(["a", "b", "c"]);
  const first = screen.getAllByRole("listitem")[0]!;
  expect(first).toHaveTextContent("Pay: 245");
  expect(first).toHaveTextContent("Topic: Editing");
  expect(first).not.toHaveTextContent("sensitive");
  expect(screen.getByText(MESSAGES.en.tracker.noDate)).toBeVisible();
});

it.each(["en", "fa"] as const)("shows the same two %s events in the calendar grid and mobile list", async (locale) => {
  fixture.locale = locale;
  const selected = card({ interview_at: date, next_action_at: "2026-06-24T09:00:00Z" });
  const far = card({ id: "later", next_action_at: "2026-11-05T10:00:00Z" });
  const labels = MESSAGES[locale].tracker;
  const calendar = await CardCalendar({ cards: [selected, far], asked: "2026-06-24" });
  renderUI(<>{calendar}{await CalendarButton()}</>, locale);
  const table = within(screen.getByRole("table"));
  const list = within(screen.getByRole("list"));
  expect(table.getAllByRole("columnheader")).toHaveLength(7);
  for (const scope of [table, list]) {
    const entries = scope.getAllByRole("link");
    expect(entries).toHaveLength(2);
    for (const entry of entries) expect(entry).toHaveAttribute("href", "/tracker/press");
    expect(entries[0]).toHaveTextContent(labels.kind.next);
    expect(entries[1]).toHaveTextContent(labels.kind.interview);
  }
  expect(screen.getByRole("link", { name: labels.monthBefore }).getAttribute("href")).toMatch(/^\/tracker\?view=calendar&month=2026-/);
  expect(screen.getByRole("link", { name: labels.monthAfter }).getAttribute("href")).toMatch(/^\/tracker\?view=calendar&month=2026-/);
  const file = screen.getByRole("link", { name: MESSAGES[locale].outside.calendar });
  expect(file).toHaveAttribute("download", "jaryan.ics");
  expect(file).toHaveAttribute("href", "/api/calendar");
});
