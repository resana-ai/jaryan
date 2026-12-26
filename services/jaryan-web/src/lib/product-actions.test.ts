// @vitest-environment node
import { createTranslator } from "next-intl";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import en from "@/i18n/messages/en.json";
import { ORG_COOKIE, SESSION_COOKIE } from "./constants";
import * as action from "./mutations";

const ui = vi.hoisted(() => ({
  refresh: vi.fn(), leave: vi.fn(), go: vi.fn(), update: vi.fn(),
  answer: {} as unknown, status: 200,
}));
vi.mock("next/cache", () => ({ refresh: ui.refresh }));
vi.mock("next/navigation", () => ({ redirect: ui.leave }));
vi.mock("@/i18n/navigation", () => ({ redirect: ui.go }));
vi.mock("next-intl/server", () => ({
  getLocale: async () => "en",
  getTranslations: async (namespace: string) => createTranslator({ locale: "en", messages: en, namespace: namespace as never }),
}));
vi.mock("next/headers", () => ({
  cookies: async () => ({
    get: (key: string) => key === SESSION_COOKIE ? { value: "test-session" } : key === ORG_COOKIE ? { value: "org_base" } : undefined,
    has: (key: string) => key === SESSION_COOKIE,
    set: ui.update,
  }),
}));

function form(input: Record<string, string | string[]>) {
  const f = new FormData();
  for (const [name, values] of Object.entries(input)) {
    for (const value of Array.isArray(values) ? values : [values]) f.append(name, value);
  }
  return f;
}

const requests: { method: string; path: string; port: string; body: unknown; org: string | null }[] = [];

beforeEach(() => {
  vi.clearAllMocks();
  ui.answer = {};
  ui.status = 200;
  requests.length = 0;
  vi.stubEnv("ENVIRONMENT", "development");
  vi.stubEnv("SESSION_SECRET", "test signing key ".repeat(3));
  vi.stubEnv("API_INTERNAL_URL", "http://127.0.0.1:9310");
  vi.stubEnv("SOURCES_INTERNAL_URL", "http://127.0.0.1:9311");
  vi.stubEnv("APP_URL", "https://jaryan.example.test");
  vi.stubGlobal("fetch", async (request: Request) => {
    const url = new URL(request.url);
    const body = await request.text();
    requests.push({
      method: request.method, path: url.pathname, port: url.port, org: request.headers.get("x-resana-org"),
      body: body ? JSON.parse(body) : undefined,
    });
    return Response.json(ui.answer, { status: ui.status });
  });
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

it("reads current membership before selecting a workspace, without persisting a rejected choice", async () => {
  ui.answer = { orgs: [{ id: "org_mine" }] };
  await expect(action.chooseWorkspace(form({ org_id: "org_other" }))).resolves.toMatchObject({
    ok: false, error: { status: 403, title: en.errors.notYourWorkspace },
  });
  expect(ui.update).not.toHaveBeenCalled();
  await expect(action.chooseWorkspace(form({ org_id: "org_mine" }))).resolves.toEqual({ ok: true });
  expect(requests.map((r) => r.path)).toEqual(["/v1/me", "/v1/me"]);
  expect(ui.update).toHaveBeenCalledExactlyOnceWith(ORG_COOKIE, "org_mine",
    expect.objectContaining({ httpOnly: true, secure: true, sameSite: "lax", path: "/" }));
});

it("saves one job, adds a tracker card only on request and can restore a dismissal", async () => {
  const entry = form({ id: "opening_a", notes: "  Read next week  " });
  await action.saveJob(entry);
  expect(requests).toHaveLength(1);
  await action.trackJob(entry);
  await action.dismissJob(form({ id: "opening_b", reason: "pay" }));
  await action.undismissJob(form({ id: "opening_b" }));
  await action.unsaveJob(entry);
  expect(requests.map((r) => [r.method, r.path, r.body])).toEqual([
    ["POST", "/v1/me/saved", { job_id: "opening_a", notes: "Read next week" }],
    ["POST", "/v1/me/tracker", { job_id: "opening_a", stage: "saved" }],
    ["PUT", "/v1/me/saved/dismissed/opening_b", { reason: "pay" }],
    ["DELETE", "/v1/me/saved/dismissed/opening_b", undefined],
    ["DELETE", "/v1/me/saved/opening_a", undefined],
  ]);
});

it.each([true, false])("submits the report with the person's exact privacy choice (%s)", async (anonymous) => {
  const input = form({ id: "post_9", reason: "scam", description: "Requests a fee" });
  if (anonymous) input.set("anonymous", "on");
  await action.reportJob(input);
  expect(requests).toHaveLength(1);
  expect(requests[0]).toMatchObject({
    method: "POST", path: "/v1/jobs/post_9/reports", port: "9310",
    body: { reason: "scam", description: "Requests a fee", anonymous },
  });
});

it("does not create an alert during preview, keeps exclusions and preserves zero matches", async () => {
  ui.answer = { estimated_weekly_matches: 0 };
  expect(await action.previewAlert("q=Designer", "intern، trainee", "Studio A\nStudio B")).toBe(0);
  expect(requests[0]).toMatchObject({
    path: "/v1/alerts/preview", body: { query: "Designer", filters: {
      negative_titles: ["intern", "trainee"], negative_employers: ["Studio A", "Studio B"],
    } },
  });
  expect(ui.refresh).not.toHaveBeenCalled();
  ui.status = 503;
  ui.answer = {};
  expect(await action.previewAlert("")).toBeNull();
  expect(ui.go).not.toHaveBeenCalled();
});

it("normalizes Persian alert times and preserves delivery channels", async () => {
  const initial = form({ id: "a7", address: "q=Editor", channels: ["email", "in_app"], frequency: "daily",
    daily_hour: "۹:۳۰", negative_titles: "intern، trainee", negative_employers: "North\nSouth" });
  await action.createAlert(initial);
  expect(ui.go).toHaveBeenCalledWith({ href: "/alerts", locale: "en" });
  expect(requests[0]).toMatchObject({ path: "/v1/alerts", body: {
    query: "Editor", daily_hour: "09:30", channels: ["email", "in_app"], frequency: "daily",
    filters: { negative_titles: ["intern", "trainee"], negative_employers: ["North", "South"] },
  } });
  initial.delete("daily_hour");
  initial.set("frequency", "weekly");
  await action.updateAlert(initial);
  expect(requests[1]).toMatchObject({ method: "PATCH", path: "/v1/alerts/a7", body: {
    daily_hour: "09:00", frequency: "weekly", weekly_day: "saturday",
  } });
  await action.switchAlert(initial);
  expect(requests[2]!.body).toEqual({ active: false });
  await action.deleteAlert(initial);
  expect(requests[3]).toMatchObject({ method: "DELETE", path: "/v1/alerts/a7" });
});

it("preserves a refused alert edit without navigating away or showing a false confirmation", async () => {
  ui.status = 403;
  ui.answer = { type: "/problems/alert-quota-exceeded", status: 403, title: "Quota exceeded" };
  const result = await action.updateAlert(form({ id: "a8", frequency: "instant" }));
  expect(result).toEqual({ ok: false, error: expect.objectContaining({
    title: "Quota exceeded", detail: en.errors.next["alert-quota-exceeded"], status: 403,
  }) });
  expect(ui.go).not.toHaveBeenCalled();
  expect(ui.refresh).not.toHaveBeenCalled();
});

it("uses Tehran civil time and never carries another card into an edited reminder", async () => {
  await action.createReminder(form({ card: "card-9", title: "Ask about the brief", scheduled_at_day: "2026-12-30", scheduled_at_time: "۹:۱۵" }));
  await action.moveReminder(form({ id: "rem-2", scheduled_at_day: "2027-01-03" }));
  await action.deleteReminder(form({ id: "rem-2" }));
  expect(requests.map(({ path, method, body }) => [method, path, body])).toEqual([
    ["POST", "/v1/me/reminders", { tracker_item_id: "card-9", title: "Ask about the brief", scheduled_at: "2026-12-30T09:15:00+03:30", channel: "in_app" }],
    ["PATCH", "/v1/me/reminders/rem-2", { scheduled_at: "2027-01-03T09:00:00+03:30" }],
    ["DELETE", "/v1/me/reminders/rem-2", undefined],
  ]);
});

it("keeps preference updates distinct from linking or unlinking an application source", async () => {
  await action.saveSettings(form({ locale: "fa", timezone: "Asia/Tehran", comms_quiet_hours_start: "۲۲:۱۵", comms_enabled: "on" }));
  await action.switchIntegration(form({ kind: "core_applications", on: "true" }));
  await action.switchIntegration(form({ kind: "core_applications" }));
  expect(requests[0]).toMatchObject({ method: "PATCH", path: "/v1/settings", body: {
    locale: "fa", timezone: "Asia/Tehran", comms_quiet_hours_start: "22:15", comms_quiet_hours_end: null, comms_enabled: true,
  } });
  expect(requests.slice(1).map((r) => [r.method, r.path])).toEqual([
    ["PUT", "/v1/me/integrations/core_applications"], ["DELETE", "/v1/me/integrations/core_applications"],
  ]);
});

it("keeps the claim mailbox on the domain email route and preserves the workspace on the source service", async () => {
  const domain = form({ id: "src91", claim_method: "email_domain", mailbox: "admin" });
  await action.claimSource(domain);
  domain.set("claim_method", "dns_txt");
  await action.claimSource(domain);
  await action.withdrawSource(form({ id: "src91", reason: "Directory retired" }));
  expect(requests.every(({ port, org }) => port === "9311" && org === "org_base")).toBe(true);
  expect(requests.map((r) => [r.path, r.body])).toEqual([
    ["/v1/sources/src91/claim", { claim_method: "email_domain", mailbox: "admin" }],
    ["/v1/sources/src91/claim", { claim_method: "dns_txt", mailbox: null }],
    ["/v1/sources/src91/opt-out", { reason: "Directory retired" }],
  ]);
});

it("keeps a reviewer in the current queue when their decision is refused", async () => {
  await action.takeReview(form({ id: "job-5" }));
  expect(requests[0]).toMatchObject({ path: "/v1/review/queue/job-5/assign", body: { take_over: false } });
  ui.status = 409;
  ui.answer = { type: "/problems/already-reviewed", status: 409, title: "Already reviewed" };
  const f = form({ id: "job-5", action: "escalate", reason: "Contact details changed", escalation_notes: "Confirm listing source" });
  await expect(action.decideReview(f)).resolves.toMatchObject({ ok: false, error: { status: 409 } });
  expect(requests[1]).toMatchObject({
    path: "/v1/review/queue/job-5/decision",
    body: { action: "escalate", reason: "Contact details changed", escalation_notes: "Confirm listing source" },
  });
  expect(ui.go).not.toHaveBeenCalled();
  ui.status = 200;
  ui.answer = {};
  await action.decideReview(form({ id: "job-6", action: "approve" }));
  expect(ui.go).toHaveBeenCalledExactlyOnceWith({ href: "/console", locale: "en" });
});

it("distinguishes administrative metadata edits, status changes and opt-out reasons", async () => {
  const initial = form({ slug: "book-jobs", name: "North Books", kind: "rss",
    access_mode: "partnership_feed", url: "https://books.example.test/openings" });
  await action.createSource(initial);
  initial.set("id", "src-1");
  await action.updateSource(initial);
  initial.set("status", "paused");
  await action.updateSource(initial);
  await action.removeSource(form({ id: "src-2", reason: "Feed withdrawn" }));
  expect(requests.every(({ port }) => port === "9311")).toBe(true);
  expect(requests.map(({ method, path, body }) => [method, path, body])).toEqual([
    ["POST", "/v1/ops/sources", { slug: "book-jobs", name: "North Books", kind: "rss", access_mode: "partnership_feed",
      url: "https://books.example.test/openings", channel_handle: null, domain: null }],
    ["PATCH", "/v1/ops/sources/src-1", { name: "North Books", url: "https://books.example.test/openings" }],
    ["PATCH", "/v1/ops/sources/src-1", { status: "paused" }],
    ["POST", "/v1/ops/sources/src-2/opt-out", { reason: "Feed withdrawn" }],
  ]);
});
