// @vitest-environment node
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { SESSION_COOKIE } from "@/lib/constants";
import { GET as feed } from "./api/calendar/[token]/route";
import { GET as calendar } from "./api/calendar/route";
import { GET as board } from "./api/export/board/route";
import { GET as personal } from "./api/export/route";
import { GET as attachment } from "./api/files/[card]/[file]/route";

const session = new Map<string, { value: string }>();
const api = "http://127.0.0.1:9310";
const request = new Request("https://jaryan.example.test/");
const transport = vi.fn<(request: Request) => Promise<Response>>();
vi.mock("next/headers", () => ({ cookies: async () => session }));
vi.mock("next-intl/server", () => ({ getLocale: async () => "fa" }));

beforeEach(() => {
  transport.mockReset();
  session.set(SESSION_COOKIE, { value: "member" });
  vi.stubGlobal("fetch", transport);
  vi.stubEnv("API_INTERNAL_URL", api);
  vi.stubEnv("ENVIRONMENT", "development");
  vi.stubEnv("SESSION_SECRET", "synthetic local value ".repeat(3));
});
afterEach(() => {
  session.clear();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

it("preserves non-ASCII card data, precise CSV bytes and calendar lines in three private downloads", async () => {
  const csv = "title,company\r\nاپراتور,Studio\r\n";
  const ics = "BEGIN:VCALENDAR\r\nEND:VCALENDAR\r\n";
  const rows = { tracker: [{ title: "اپراتور", status: "interview" }] };
  transport.mockResolvedValueOnce(Response.json(rows))
    .mockResolvedValueOnce(new Response(csv))
    .mockResolvedValueOnce(new Response(ics));
  const downloads = [await personal(), await board(), await calendar()];
  expect(await downloads[0]!.json()).toEqual(rows);
  expect(await downloads[1]!.text()).toBe(csv);
  expect(await downloads[2]!.text()).toBe(ics);
  expect(downloads.map(({ headers }) => headers.get("Content-Disposition"))).toEqual([
    'attachment; filename="jaryan-data.json"', 'attachment; filename="jaryan-board.csv"', 'attachment; filename="jaryan.ics"',
  ]);
  expect(downloads.map(({ headers }) => headers.get("Content-Type")?.split(";")[0])).toEqual([
    "application/json", "text/csv", "text/calendar",
  ]);
  expect(transport.mock.calls.map(([input]) => new URL(input.url).pathname)).toEqual([
    "/v1/me/export.json", "/v1/me/tracker.csv", "/v1/me/calendar.ics",
  ]);
  for (const download of downloads) expect(download.headers.get("Cache-Control")).toBe("no-store");
  for (const [input] of transport.mock.calls) {
    expect(input.method).toBe("GET");
    expect(input.headers.get("Authorization")).toBe("Bearer member");
    expect(input.headers.get("Accept-Language")).toBe("fa");
  }
});

it.each([401, 503])("never downloads an upstream %i response as user data", async (status) => {
  for (const handler of [personal, board, calendar]) {
    transport.mockResolvedValueOnce(Response.json({ detail: "internal error" }, { status }));
    const response = await handler();
    expect(response.status).toBe(status);
    expect(response.headers.has("Content-Disposition")).toBe(false);
    expect(await response.text()).not.toContain("internal error");
  }
});

it("distinguishes a missing subscription from temporary downtime and supports signed-out calendars", async () => {
  session.clear();
  const read = (token: string) => feed(request, { params: Promise.resolve({ token }) });
  const sample = "i".repeat(43);
  const invalid = await read("incomplete");
  expect(invalid.status).toBe(404);
  expect(transport).not.toHaveBeenCalled();
  transport.mockResolvedValueOnce(Response.json({}, { status: 404 }))
    .mockResolvedValueOnce(Response.json({}, { status: 502 }))
    .mockResolvedValueOnce(new Response("BEGIN:VCALENDAR"));
  const missing = await read(sample);
  expect(missing.status).toBe(404);
  expect(await missing.json()).toEqual(await invalid.json());
  const busy = await read(sample);
  expect(busy.status).toBe(503);
  expect(busy.headers.get("Retry-After")).toBe("300");
  const ok = await read(sample);
  expect(await ok.text()).toBe("BEGIN:VCALENDAR");
  expect(ok.headers.get("Cache-Control")).toBe("private, no-store");
  expect(ok.headers.get("X-Robots-Tag")).toBe("noindex");
  expect(ok.headers.get("Referrer-Policy")).toBe("no-referrer");
  for (const [input] of transport.mock.calls) {
    expect(input.url).toBe(api + "/v1/calendar-feeds/" + sample);
    expect(input.headers.has("Authorization")).toBe(false);
  }
});

it("opens an attachment only after resolving the exact card and file together", async () => {
  const card = "00000000-0000-4000-8000-000000000001";
  const file = "00000000-0000-4000-8000-000000000002";
  const get = (ids: { card: string; file: string }) => attachment(request, { params: Promise.resolve(ids) });
  expect((await get({ card: "", file })).status).toBe(404);
  expect((await get({ card, file: "missing" })).status).toBe(404);
  expect(transport).not.toHaveBeenCalled();
  const url = "https://files.example.test/download";
  transport.mockResolvedValueOnce(Response.json({}, { status: 404 }))
    .mockResolvedValueOnce(Response.json({ url }));
  const gone = await get({ card, file });
  expect(gone.status).toBe(404);
  expect(gone.headers.has("Location")).toBe(false);
  const result = await get({ card, file });
  expect(transport.mock.calls[1]![0].url).toBe(api + "/v1/me/tracker/" + card + "/files/" + file + "/link");
  expect(result.status).toBe(303);
  expect(result.headers.get("Location")).toBe(url);
  expect(result.headers.get("Referrer-Policy")).toBe("no-referrer");
  expect(result.headers.get("Cache-Control")).toBe("no-store");
});
