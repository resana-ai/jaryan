import { beforeEach, expect, it, vi } from "vitest";
import { translator } from "@/test/intl";
import { api, sourcesApi } from "./api/client";
import { archiveCard, createAlert, createReminder, linkMeeting, moveCard, previewAlert, reportJob, saveJob, setPolicy, updateCard, withdrawSource } from "./mutations";

vi.mock("next/cache", () => ({ refresh: vi.fn() }));
vi.mock("next/headers", () => ({ cookies: vi.fn() }));
vi.mock("next/navigation", () => ({ redirect: (to: string) => { throw new Error(`redirect ${to}`); } }));
vi.mock("next-intl/server", () => ({ getLocale: async () => "fa", getTranslations: async (name: string) => translator(name) }));
vi.mock("@/i18n/navigation", () => ({ redirect: ({ href }: { href: string }) => { throw new Error(`to ${href}`); } }));
vi.mock("./session", () => ({ getMe: vi.fn() }));
vi.mock("./api/client", async (original) => ({ ...(await original<object>()), api: vi.fn(), sourcesApi: vi.fn() }));

const ID = "11111111-1111-4111-8111-111111111111";
const call = vi.fn();
const answer = (status: number, error?: object) => call.mockResolvedValue({ data: error ? undefined : {}, error, response: new Response(null, { status }) });
const form = (fields: Record<string, string | string[]>) => {
  const data = new FormData();
  for (const [name, value] of Object.entries(fields)) for (const one of [value].flat()) data.append(name, one);
  return data;
};

beforeEach(() => {
  call.mockReset();
  answer(200);
  const client = Object.fromEntries(["GET", "POST", "PUT", "PATCH", "DELETE"].map((method) => [method, (path: string, init: object) => call(method, path, init)]));
  vi.mocked(api).mockResolvedValue(client as never);
  vi.mocked(sourcesApi).mockResolvedValue(client as never);
});
const sent = () => call.mock.lastCall! as [string, string, { body?: Record<string, unknown>; params?: object }];

it("makes an alert of the search in the address and goes to the list", async () => {
  const fields = { address: "q=طراح&city=تهران&pay=30000000", frequency: "weekly", weekly_day: "sunday", daily_hour: "۹:۳۰", channels: ["in_app", "email"], negative_titles: "کارآموز، فروش" };
  await expect(createAlert(form(fields))).rejects.toThrow("to /alerts");
  expect(sent()[2].body).toMatchObject({
    query: "طراح",
    filters: { location_city: ["تهران"], salary_min: 300_000_000, negative_titles: ["کارآموز", "فروش"], negative_employers: [] },
    frequency: "weekly", weekly_day: "sunday", daily_hour: "09:30", channels: ["in_app", "email"],
  });
});

it("keeps the person on the form and says what to do when a limit is reached", async () => {
  answer(403, { type: "https://resana.ai/problems/alert-quota-exceeded", title: "سقف هشدار فوری پر است", status: 403 });
  const result = await createAlert(form({ address: "", frequency: "instant" }));
  expect(result).toMatchObject({ ok: false, error: { status: 403, title: "سقف هشدار فوری پر است" } });
  expect(result.ok === false && result.error.detail).toMatch(/هشدار روزانه یا هفتگی.*سقف ندارد/);
  expect(result.ok === false && result.error.detail).toContain("هشدارهای فوری را متوقف کنید");
});

it("reads interview and reminder times as Tehran's", async () => {
  await updateCard(form({ id: ID, version: "3", title: "طراح", lane: "interview", "extra.ab12": "۷۰٬۰۰۰٬۰۰۰", "number.ab12": "1", "extra.cd34": "", interview_at_day: "2026-12-30", interview_at_time: "۱۴:۳۰" }));
  expect(sent()[2].body).toMatchObject({ interview_at: "2026-12-30T14:30:00+03:30", next_action_at: null, lane: "interview", extra: { ab12: "70000000" } });
  await createReminder(form({ title: "پیگیری", scheduled_at_day: "2026-12-31", channel: "email" }));
  expect(sent()[2].body).toMatchObject({ scheduled_at: "2026-12-31T09:00:00+03:30", channel: "email" });
});

it("sends the version with every change of a card", async () => {
  await moveCard(form({ id: ID, version: "7", lane: "offer" }));
  expect(JSON.stringify(sent()[2])).toContain("7");
  await expect(archiveCard(form({ id: ID, version: "8" }))).rejects.toThrow("to /tracker");
  expect(sent()[2].params).toMatchObject({ query: { version: 8 } });
});

it("puts a meeting of Vaght on a card, by its id and time only", async () => {
  await linkMeeting(form({ id: ID, booking_id: "bkg_1", starts_at: "2026-12-30T11:00:00Z" }));
  expect(sent()[1]).toContain("/meeting");
  expect(sent()[2].body).toEqual({ booking_id: "bkg_1", starts_at: "2026-12-30T11:00:00Z" });
});

it.each(["report-already-anonymous", "report-not-anonymous", "report-text-changed"])("keeps the original report on %s", async (code) => {
  const title = "این گزارش پیش‌تر ثبت شده است";
  answer(409, { type: "/problems/" + code, title, status: 409 });
  const result = await reportJob(form({ id: ID, reason: "wrong_info", anonymous: "on", description: "تغییر ساعت" }));
  expect(result).toMatchObject({ ok: false, error: { status: 409, code, title, detail: expect.stringContaining("تغییری نکرده") } });
  expect(call).toHaveBeenCalledTimes(1);
  expect(sent()[2].body).toMatchObject({ anonymous: true, description: "تغییر ساعت" });
});

it("marks the field that the API refused", async () => {
  answer(422, { type: "about:blank", title: "نامعتبر", status: 422, errors: [{ loc: ["body", "reason"], msg: "x", type: "x" }] });
  const result = await reportJob(form({ id: ID, reason: "x" }));
  expect(result).toMatchObject({ ok: false, error: { fields: { reason: "این مقدار درست نیست" } } });
});

it("signs in again when the session is over, and refuses a made-up id", async () => {
  answer(401, {});
  await expect(saveJob(form({ id: ID }))).rejects.toThrow("redirect /api/auth/refresh");
  await expect(saveJob(form({ id: "../me" }))).rejects.toThrow("Invalid id");
});

it("says that a preview is not known instead of zero", async () => {
  answer(503, {});
  expect(await previewAlert("q=a")).toBeNull();
});

it("previews the same title and employer exclusions as the saved alert", async () => {
  await previewAlert("q=python", "کارآموز، Senior", "Agency, Test");
  expect(sent()[2].body).toMatchObject({
    query: "python", filters: { negative_titles: ["کارآموز", "Senior"], negative_employers: ["Agency", "Test"] },
  });
});

it("records a policy only as it was ticked, and withdraws a source on its own path", async () => {
  await setPolicy(form({ id: ID, allowed_access_modes: "partnership_feed", redistribution: "on", requests_per_minute: "۱۲" }));
  expect(sent()[2].body).toMatchObject({ redistribution: true, robots_allowed: false, tos_reviewed: false, requests_per_minute: 12 });
  await withdrawSource(form({ id: ID, sure: "on" }));
  expect(sent()[1]).toContain("/opt-out");
});
