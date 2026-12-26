import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { cookies } from "next/headers";
import { api } from "./api/client";
import { getMeetings } from "./vaght";

vi.mock("react", async (original) => ({ ...(await original<object>()), cache: (fn: unknown) => fn }));
vi.mock("next/headers", () => ({ cookies: vi.fn() }));
vi.mock("./api/client", () => ({ api: vi.fn() }));
vi.mock("./oidc", () => ({ discover: async () => ({ token_endpoint: "http://core.test/oauth/token" }) }));

const later = (hours: number) => new Date(Date.now() + hours * 3_600_000).toISOString();
const meeting = (id: string, hours: number, status = "confirmed") => ({ id, status, start: later(hours), end: later(hours + 1), event_type_title: "مصاحبه", host_display_name: "آوند" });
const network = vi.fn();
const siblings = (data: object[]) => vi.mocked(api).mockResolvedValue({ GET: async () => ({ data }) } as never);

beforeEach(() => {
  vi.stubGlobal("fetch", network.mockReset());
  vi.mocked(cookies).mockResolvedValue({ get: () => ({ value: "person-token" }) } as never);
  siblings([{ id: "vaght", url: "http://vaght.test", api_url: "http://api.vaght.test" }]);
});
afterEach(() => vi.unstubAllGlobals());

it("reads the coming meetings with a token that is for Vaght alone", async () => {
  network
    .mockResolvedValueOnce(Response.json({ access_token: "vaght-token" }))
    .mockResolvedValueOnce(Response.json({ items: [meeting("bkg_2", 48), meeting("bkg_0", -5), meeting("bkg_3", 9, "cancelled"), meeting("bkg_1", 24)] }));
  expect((await getMeetings())?.map((item) => item.id)).toEqual(["bkg_1", "bkg_2"]);
  const [[core, asked], [vaght, read]] = network.mock.calls as [[string, { body: URLSearchParams }], [string, { headers: Record<string, string> }]];
  expect(core).toBe("http://core.test/oauth/token");
  expect(Object.fromEntries(asked.body)).toMatchObject({ audience: "vaght", subject_token: "person-token", client_id: "jaryan-web" });
  expect(vaght).toContain("http://api.vaght.test/v1/me/bookings");
  expect(read.headers.Authorization).toBe("Bearer vaght-token");
});

it("says that Vaght cannot be read, and never sends the person's own token there", async () => {
  network.mockResolvedValueOnce(Response.json({ error: "invalid_target" }, { status: 400 }));
  expect(await getMeetings()).toBeNull();
  expect(network).toHaveBeenCalledTimes(1);
  network.mockRejectedValueOnce(new Error("timeout"));
  expect(await getMeetings()).toBeNull();
  network.mockClear();
  siblings([]);
  expect(await getMeetings()).toBeNull();
  expect(network).not.toHaveBeenCalled();
});
