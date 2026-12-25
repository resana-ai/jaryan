import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ComponentProps } from "react";
import { beforeEach, expect, it, vi } from "vitest";
import NewAlertPage from "@/app/[locale]/(app)/alerts/new/page";
import { cities, fresh, valuesOf } from "@/lib/alerts";
import { MESSAGES, renderUI, translator } from "@/test/intl";
import { AlertForm } from "./alert-form";
import { JobSearch } from "./job-search";
import { ActiveFilters, SavedSearches } from "./search-tools";

const fixture = vi.hoisted(() => ({
  address: "", replace: vi.fn(), readSentence: vi.fn(),
  createAlert: vi.fn(), updateAlert: vi.fn(), previewAlert: vi.fn(),
  keepSearch: vi.fn(), forgetSearch: vi.fn(), get: vi.fn(),
}));
vi.mock("@/lib/api/client", () => ({ api: async () => ({ GET: fixture.get }) }));
vi.mock("@/lib/mutations", () => fixture);
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(fixture.address),
  notFound: () => { throw new Error("missing search"); },
}));
vi.mock("next-intl/server", () => ({
  getTranslations: async (ns: string) => translator(ns, "en"),
  getLocale: async () => "en",
  setRequestLocale: vi.fn(),
}));
vi.mock("@/i18n/navigation", () => ({
  Link: ({ scroll, ...props }: ComponentProps<"a"> & { scroll?: boolean }) => <a data-scroll={scroll} {...props} />,
  usePathname: () => "/jobs",
  useRouter: () => ({ replace: fixture.replace }),
}));

const en = MESSAGES.en;
const rows = (data: unknown) => ({ response: new Response(null, { status: 200 }), data });
beforeEach(() => {
  vi.resetAllMocks();
  fixture.address = "";
  fixture.replace.mockImplementation((path: string) => { fixture.address = path.split("?")[1] ?? ""; });
  for (const write of [fixture.createAlert, fixture.updateAlert, fixture.keepSearch, fixture.forgetSearch]) {
    write.mockResolvedValue({ ok: true });
  }
});

it("keeps plain links for removing one selection at a time, including repeated fields", async () => {
  expect(await ActiveFilters({ address: "q=News" })).toBeNull();
  const address = "q=News&city=Yazd&city=Tehran&remote=hybrid&pay=8000000&within=7d";
  renderUI((await ActiveFilters({ address }))!, "en");
  const links = screen.getAllByRole("link");
  expect(links).toHaveLength(5);
  for (const item of links) {
    const rest = new URL(item.getAttribute("href")!, "https://jaryan.example.test");
    expect(rest.pathname).toBe("/jobs");
    expect(rest.searchParams.get("q")).toBe("News");
    expect(rest.searchParams.size).toBe(5);
    expect(item).toHaveAccessibleName(/^Remove /);
  }
  expect(screen.getByRole("link", { name: "Remove Yazd" })).toHaveAttribute("href", "/jobs?" + address.replace("city=Yazd&", ""));
  expect(screen.getByText(en.filters.withinValues["7d"])).toBeVisible();
  expect(screen.getByText(en.job.remote.hybrid)).toBeVisible();
});

it("restores a saved search including both cities and asks before forgetting it", async () => {
  fixture.get.mockResolvedValueOnce(rows([])).mockResolvedValueOnce(rows([
    { id: "a", name: "Two desks", query: "News", filters: { location_city: ["Yazd", "Tehran"] } },
    { id: "b", name: "All openings", query: null, filters: {} },
  ]));
  expect(await SavedSearches({ address: "" })).toBeNull();
  const address = "q=News&city=Yazd&city=Tehran";
  renderUI((await SavedSearches({ address }))!, "en");
  expect(screen.getByRole("link", { name: "Two desks" })).toHaveAttribute("aria-current", "true");
  expect(screen.getByRole("link", { name: "Two desks" })).toHaveAttribute("href", "/jobs?" + address);
  expect(screen.getByRole("link", { name: "All openings" })).toHaveAttribute("href", "/jobs");
  await userEvent.click(screen.getByRole("button", { name: en.jobs.forget }));
  const question = await screen.findByRole("alertdialog");
  expect(question).toHaveTextContent("Two desks");
  expect(fixture.forgetSearch).not.toHaveBeenCalled();
  await userEvent.click(within(question).getByRole("button", { name: en.jobs.forget }));
  await waitFor(() => expect(fixture.forgetSearch).toHaveBeenCalledOnce());
  expect(fixture.forgetSearch.mock.calls[0]![0].get("id")).toBe("a");
});

it("saves the exact current query only after naming it", async () => {
  fixture.get.mockResolvedValue(rows([]));
  renderUI((await SavedSearches({ address: "q=News&skill=Reporting" }))!, "en");
  const user = userEvent.setup();
  await user.click(screen.getByText(en.jobs.keep));
  expect(fixture.keepSearch).not.toHaveBeenCalled();
  await user.type(screen.getByRole("textbox"), "News desk");
  await user.click(screen.getByRole("button", { name: en.jobs.keepSave }));
  await waitFor(() => expect(fixture.keepSearch).toHaveBeenCalledOnce());
  expect(Object.fromEntries(fixture.keepSearch.mock.calls[0]![0])).toEqual({
    address: "q=News&skill=Reporting", name: "News desk", _idem: expect.stringMatching(/^[a-f0-9-]{36}$/),
  });
});

it("keeps the search term while resetting pagination on sort and filters, without hiding results", async () => {
  fixture.address = "q=News&city=Yazd&page=4";
  const user = userEvent.setup();
  renderUI(<JobSearch cities={[]}>Editor</JobSearch>, "en");
  const box = screen.getByRole("searchbox", { name: en.filters.search });
  expect(box).toHaveValue("News");
  const filters = screen.getByRole("button", { name: /Filters/ });
  expect(filters).toHaveAttribute("aria-expanded", "false");
  await user.click(filters);
  expect(filters).toHaveAttribute("aria-expanded", "true");
  await user.selectOptions(screen.getByRole("combobox", { name: en.filters.sort }), "date_desc");
  expect(fixture.replace).toHaveBeenLastCalledWith("/jobs?q=News&city=Yazd&sort=date_desc", { scroll: false });
  await user.click(screen.getByRole("button", { name: en.filters.clear }));
  expect(fixture.replace).toHaveBeenLastCalledWith("/jobs?q=News&sort=date_desc", { scroll: false });
  fireEvent.change(box, { target: { value: "   Press   " } });
  await waitFor(() => expect(fixture.replace).toHaveBeenLastCalledWith("/jobs?q=Press&sort=date_desc", { scroll: false }));
  expect(fixture.readSentence).not.toHaveBeenCalled();
  expect(screen.getByRole("region", { name: en.filters.results })).toHaveTextContent("Editor");
});

it("requires an explicit choice for sentence interpretation and shows any skipped criteria", async () => {
  fixture.address = "q=Remote+news+editing&city=Yazd&remote=onsite&page=3";
  fixture.readSentence.mockResolvedValue({ address: "q=News&remote=remote&skill=Editing&skill=Reporting", skipped: ["flexible shifts"] });
  renderUI(<JobSearch cities={[]}>Results</JobSearch>, "en");
  expect(screen.getByRole("status")).toHaveTextContent(en.filters.understandHint);
  expect(fixture.readSentence).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: en.filters.understand }));
  expect(fixture.readSentence).toHaveBeenCalledWith("Remote news editing");
  expect(fixture.replace).toHaveBeenCalledWith("/jobs?city=Yazd&q=News&remote=remote&skill=Editing&skill=Reporting", { scroll: false });
  expect(screen.getByRole("status")).toHaveTextContent("flexible shifts");
  expect(screen.getByRole("searchbox")).toHaveValue("News");
  expect(fixture.keepSearch).not.toHaveBeenCalled();
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "Publisher" } });
  expect(screen.queryByText(/flexible shifts/)).toBeNull();
});

it.each(["fa", "en"] as const)("keeps a newer %s query when sentence interpretation finishes late", async (locale) => {
  const pending = Promise.withResolvers<{ address: string; skipped: string[] }>();
  const t = MESSAGES[locale].filters;
  const next = locale === "fa" ? "دبیر" : "Editor";
  fixture.address = "q=Remote+news+editing&city=Yazd";
  fixture.readSentence.mockReturnValueOnce(pending.promise);
  renderUI(<JobSearch cities={[]}>Editor</JobSearch>, locale);
  await userEvent.click(screen.getByRole("button", { name: t.understand }));
  const input = screen.getByRole("searchbox");
  fireEvent.change(input, { target: { value: next } });
  await act(async () => pending.resolve({ address: "q=Old&remote=remote", skipped: ["previous response"] }));
  expect(input).toHaveValue(next);
  expect(screen.queryByText(/previous response/)).toBeNull();
  await waitFor(() => expect(fixture.replace).toHaveBeenCalledOnce());
  const params = new URL(fixture.replace.mock.calls[0]![0], "https://jaryan.example.test").searchParams;
  expect(Object.fromEntries(params)).toEqual({ q: next, city: "Yazd" });
});

it("keeps a manual filter choice made while sentence interpretation is pending", async () => {
  const pending = Promise.withResolvers<{ address: string; skipped: string[] }>();
  fixture.address = "q=Remote+news+editing&city=Yazd";
  fixture.readSentence.mockReturnValueOnce(pending.promise);
  renderUI(<JobSearch cities={[]}>Editor</JobSearch>, "en");
  await userEvent.click(screen.getByRole("button", { name: en.filters.understand }));
  await userEvent.click(screen.getByRole("button", { name: en.filters.clear }));
  await act(async () => pending.resolve({ address: "q=News&remote=remote", skipped: [] }));
  expect(fixture.replace).toHaveBeenCalledExactlyOnceWith("/jobs?q=Remote+news+editing", { scroll: false });
  expect(screen.getByRole("searchbox")).toHaveValue("Remote news editing");
});

it("uses the newest estimate and excludes old matches while the edited alert is being counted", async () => {
  const first = Promise.withResolvers<number>();
  fixture.previewAlert.mockReturnValueOnce(first.promise).mockResolvedValueOnce(0);
  fixture.get.mockResolvedValue(rows({ facets: { cities: [{ value: "Yazd", count: 2 }] } }));
  const initial = fresh({ q: "News", remote: "hybrid", sort: "salary_desc", page: "5" });
  expect(initial.address).toBe("q=News&remote=hybrid");
  const { container } = renderUI(<AlertForm initial={initial} cities={await cities()} />, "en");
  expect(fixture.get).toHaveBeenCalledWith("/v1/jobs", { params: { query: { page_size: 1 } } });
  expect(screen.getByText(en.alerts.counting)).toBeVisible();
  fireEvent.change(screen.getByPlaceholderText(en.alerts.wordsHint), { target: { value: "Reporter" } });
  fireEvent.change(container.querySelector('[name="negative_titles"]')!, { target: { value: "Intern" } });
  expect(await screen.findByText(en.alerts.previewNone, {}, { timeout: 1800 })).toBeVisible();
  expect(fixture.previewAlert).toHaveBeenLastCalledWith("q=Reporter&remote=hybrid", "Intern", "");
  await act(async () => first.resolve(156));
  expect(container.querySelector("[data-estimate]")).toHaveTextContent("0");
  expect(screen.queryByText(en.alerts.previewMany)).toBeNull();
  expect(fixture.createAlert).not.toHaveBeenCalled();
});

const saved = "0ba0ceef-3210-4072-999d-345f121c4930";
const review = (terms: Record<string, string | string[]>) => NewAlertPage({
  params: Promise.resolve({ locale: "en" }), searchParams: Promise.resolve(terms),
});
it("loads only the selected saved search into an editable draft and waits for Create", async () => {
  fixture.get.mockImplementation(async (path: string) => path === "/v1/jobs" ? rows({ facets: {} }) : rows([
    { id: "other", name: "Different search", query: "Other", filters: {} },
    { id: saved, name: "Editorial shortlist", query: "Copy editor", filters: { remote_mode: ["hybrid"], location_city: ["Yazd", "Tehran"] } },
  ]));
  fixture.previewAlert.mockResolvedValueOnce(8);
  const { container } = renderUI(await review({ saved, q: "Ignored", city: "Also ignored" }), "en");
  expect(await screen.findByText(en.alerts.previewNote)).toBeVisible();
  expect(fixture.get).toHaveBeenCalledWith("/v1/me/searches");
  expect(container.querySelector('[name="name"]')).toHaveValue("Editorial shortlist");
  expect(screen.getByPlaceholderText(en.alerts.wordsHint)).toHaveValue("Copy editor");
  expect(fixture.previewAlert).toHaveBeenCalledExactlyOnceWith("q=Copy+editor&city=Yazd&city=Tehran&remote=hybrid", "", "");
  expect(fixture.createAlert).not.toHaveBeenCalled();
  expect(fixture.updateAlert).not.toHaveBeenCalled();
});

it("never substitutes an unfiltered alert for an absent, ambiguous or malformed saved search", async () => {
  fixture.get.mockImplementation(async (path: string) => path === "/v1/jobs" ? rows({ facets: {} }) : rows([]));
  for (const id of [saved, [saved, saved], "", "missing"]) {
    await expect(review({ saved: id })).rejects.toThrow("missing search");
  }
  expect(fixture.get.mock.calls.filter(([path]) => path === "/v1/me/searches")).toHaveLength(1);
  expect(fixture.previewAlert).not.toHaveBeenCalled();
  expect(fixture.createAlert).not.toHaveBeenCalled();
});

it("retains ordinary links from the search results without fetching saved queries", async () => {
  fixture.get.mockResolvedValueOnce(rows({ facets: { cities: [] } }));
  fixture.previewAlert.mockResolvedValueOnce(4);
  renderUI(await review({ q: "Design", skill: ["Print", "Layout"], sort: "date_desc" }), "en");
  expect(await screen.findByText(en.alerts.previewNote)).toBeVisible();
  expect(fixture.get).toHaveBeenCalledExactlyOnceWith("/v1/jobs", { params: { query: { page_size: 1 } } });
  expect(fixture.previewAlert).toHaveBeenCalledExactlyOnceWith("q=Design&skill=Print&skill=Layout", "", "");
  expect(fixture.createAlert).not.toHaveBeenCalled();
});

it("allows a new alert even if counting is unavailable, with at least one explicit channel", async () => {
  const user = userEvent.setup();
  fixture.previewAlert.mockRejectedValueOnce(new Error("unavailable"));
  const { container } = renderUI(<AlertForm initial={fresh({ q: "Reporter" })} cities={[]} />, "en");
  expect(await screen.findByText(en.alerts.previewFailed)).toBeVisible();
  const create = screen.getByRole("button", { name: en.alerts.create });
  await user.click(container.querySelector('[name="channels"][value="in_app"]')!);
  expect(create).toBeDisabled();
  expect(screen.getByRole("link", { name: en.alerts.quietSettings })).toHaveAttribute("href", "/account");
  await user.click(container.querySelector('[name="channels"][value="email"]')!);
  await user.selectOptions(container.querySelector('[name="frequency"]')!, "weekly");
  await user.selectOptions(container.querySelector('[name="weekly_day"]')!, "monday");
  await user.click(create);
  await waitFor(() => expect(fixture.createAlert).toHaveBeenCalledOnce());
  const input = fixture.createAlert.mock.calls[0]![0] as FormData;
  expect(input.getAll("channels")).toEqual(["email"]);
  expect(input.get("frequency")).toBe("weekly");
  expect(input.get("weekly_day")).toBe("monday");
  expect(input.get("daily_hour")).toBe("09:00");
  expect(fixture.updateAlert).not.toHaveBeenCalled();
});

it("edits an existing alert in Persian and omits schedule fields for instant delivery", async () => {
  const initial = valuesOf({
    id: "alert_5", name: "اخبار", query: "خبرنگار", active: true, filters: { negative_titles: ["کارآموز", "کارورز"] },
    frequency: "weekly", channels: ["in_app"], timezone: "Asia/Tehran", daily_hour: null, weekly_day: null,
    hourly_cap: 5, estimated_weekly_matches: null, matches_count: 0, last_matched_at: null, last_delivered_at: null,
    created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z",
  });
  fixture.previewAlert.mockResolvedValueOnce(102);
  const { container } = renderUI(<AlertForm initial={initial} cities={[]} />, "fa");
  const t = MESSAGES.fa.alerts;
  expect(await screen.findByText(t.previewMany)).toBeVisible();
  expect(container.querySelector('[name="negative_titles"]')).toHaveValue("کارآموز، کارورز");
  await userEvent.selectOptions(container.querySelector('[name="frequency"]')!, "instant");
  expect(container.querySelector('[name="daily_hour"]')).toBeNull();
  expect(container.querySelector('[name="weekly_day"]')).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: t.save }));
  await waitFor(() => expect(fixture.updateAlert).toHaveBeenCalledOnce());
  const input = fixture.updateAlert.mock.calls[0]![0] as FormData;
  expect(input.get("id")).toBe("alert_5");
  expect(input.has("daily_hour")).toBe(false);
  expect(fixture.createAlert).not.toHaveBeenCalled();
});
