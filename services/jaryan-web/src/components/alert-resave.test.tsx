import { fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import JobsPage from "@/app/[locale]/(public)/jobs/page";
import { fresh, initialAlert } from "@/lib/alerts";
import { addressOf, filtersOf, rials, searchOf } from "@/lib/jobs";
import { MESSAGES, renderUI, translator } from "@/test/intl";
import { AlertForm } from "./alert-form";
import { FilterFields } from "./filter-fields";

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), createAlert: vi.fn(), updateAlert: vi.fn(), previewAlert: vi.fn() }));
vi.mock("@/lib/api/client", () => ({ api: async () => ({ GET: api.get, POST: api.post }) }));
vi.mock("@/lib/session", () => ({ getMe: async () => null }));
vi.mock("@/lib/saved", () => ({ savedIds: async () => new Set<string>() }));
vi.mock("next-intl/server", () => ({
  setRequestLocale: vi.fn(),
  getTranslations: async (namespace: string) => translator(namespace, "en"),
}));
vi.mock("@/lib/mutations", () => api);
vi.mock("@/i18n/navigation", () => ({ Link: "a" }));

beforeEach(() => {
  vi.resetAllMocks();
  api.previewAlert.mockResolvedValue(5);
  api.createAlert.mockResolvedValue({ ok: true });
  api.updateAlert.mockResolvedValue({ ok: true });
});

function Search({ changed }: { changed: (next: URLSearchParams) => void }) {
  const [address, setAddress] = useState("company=First&pay=1600");
  return (
    <>
      <FilterFields address={new URLSearchParams(address)} onChange={changed} />
      <button type="button" onClick={() => setAddress("company=Second")}>Next search</button>
    </>
  );
}

describe.each(["en", "fa"] as const)("alert criteria and schedule in %s", (locale) => {
  const t = MESSAGES[locale];
  const amount = locale === "fa" ? "۲٬۵۰۰٬۰۰۰٫۷" : "2,500,000.7";

  it("carries exclusions from the selected saved search into the private preview and explicit submission", async () => {
    const saved = "43849226-fd3b-493b-a520-a5fceaf11203";
    const filters = { negative_titles: ["Intern", "Trainee"], negative_employers: ["Studio"], salary_min: 25_000_007 };
    api.get.mockResolvedValue({ response: new Response(null), data: [{ id: saved, name: "Design", query: "UX", filters }] });
    const { container } = renderUI(<AlertForm initial={await initialAlert({ saved })} cities={[]} />, locale);
    expect(await screen.findByText(t.alerts.previewNote)).toBeVisible();
    expect(api.previewAlert).toHaveBeenCalledExactlyOnceWith("q=UX&pay=2500000.7", "Intern، Trainee", "Studio");
    expect(api.createAlert).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: t.alerts.create }));
    await waitFor(() => expect(api.createAlert).toHaveBeenCalledOnce());
    const sent = api.createAlert.mock.calls[0]![0] as FormData;
    expect(sent.get("negative_titles")).toBe("Intern، Trainee");
    expect(sent.get("negative_employers")).toBe("Studio");
    expect(filtersOf(searchOf(String(sent.get("address"))))).toEqual({ salary_min: 25_000_007 });
    expect(container.querySelector('[name="address"]')).toHaveValue("q=UX&pay=2500000.7");
  });

  it("preserves the edited weekday and local time when trying another frequency and switching back", async () => {
    const hour = locale === "fa" ? "۱۸:۴۵" : "18:45";
    const { container } = renderUI(<AlertForm initial={{ ...fresh({}), id: "watch", frequency: "weekly" }} cities={[]} />, locale);
    const frequency = container.querySelector('[name="frequency"]')!;
    await userEvent.selectOptions(container.querySelector('[name="weekly_day"]')!, "friday");
    fireEvent.change(container.querySelector('[name="daily_hour"]')!, { target: { value: hour } });
    await userEvent.selectOptions(frequency, "instant");
    expect(container.querySelector('[name="daily_hour"]')).toBeNull();
    expect(container.querySelector('[name="weekly_day"]')).toBeNull();
    await userEvent.selectOptions(frequency, "weekly");
    await userEvent.click(screen.getByRole("button", { name: t.alerts.save }));
    await waitFor(() => expect(api.updateAlert).toHaveBeenCalledOnce());
    const sent = api.updateAlert.mock.calls[0]![0] as FormData;
    expect(sent.get("weekly_day")).toBe("friday");
    expect(sent.get("daily_hour")).toBe(hour);
  });

  it("blocks a malformed salary instead of changing or dropping it, then saves the corrected amount to the rial", async () => {
    const initial = { ...fresh({ pay: "1000" }), id: "watch" };
    renderUI(<AlertForm initial={initial} cities={[]} />, locale);
    const pay = screen.getByPlaceholderText(t.filters.payHint);
    const save = screen.getByRole("button", { name: t.alerts.save });
    fireEvent.change(pay, { target: { value: locale === "fa" ? "۱۲٬۳" : "12,3" } });
    await userEvent.click(save);
    expect(pay).toBeInvalid();
    expect(api.updateAlert).not.toHaveBeenCalled();
    fireEvent.change(pay, { target: { value: amount } });
    fireEvent.blur(pay);
    expect(pay).toBeValid();
    await userEvent.click(save);
    await waitFor(() => expect(api.updateAlert).toHaveBeenCalledOnce());
    const sent = api.updateAlert.mock.calls[0]![0] as FormData;
    expect(filtersOf(searchOf(String(sent.get("address"))))).toEqual({ salary_min: 25_000_007 });
  });

  it("follows a different search without restoring the removed salary when leaving the field", async () => {
    const changed = vi.fn();
    renderUI(<Search changed={changed} />, locale);
    await userEvent.click(screen.getByText("Next search"));
    const pay = screen.getByPlaceholderText(t.filters.payHint);
    expect(pay).toHaveValue("");
    expect(screen.getByLabelText(t.filters.company)).toHaveValue("Second");
    fireEvent.blur(pay);
    expect(changed.mock.calls.every(([next]) => !next.has("pay"))).toBe(true);
  });
});

it("reopens a long saved search through the body endpoint without truncating it to the GET limit", async () => {
  const skills = Array.from({ length: 30 }, (_, i) => "skill-" + i);
  const address = addressOf("Design", { skills, remote_mode: ["hybrid"] });
  const answer = { response: new Response(null), data: { jobs: [], total: 0, facets: {} } };
  api.get.mockResolvedValue(answer);
  api.post.mockResolvedValue(answer);
  await JobsPage({
    params: Promise.resolve({ locale: "en" }),
    searchParams: Promise.resolve({ ...searchOf(address), page: "2", sort: "date_desc" }),
  });
  expect(api.post).toHaveBeenCalledExactlyOnceWith("/v1/jobs/search", {
    body: { query: "Design", filters: { skills, remote_mode: ["hybrid"] }, page: 2, page_size: 20, sort: "date_desc" },
  });
  expect(api.get).not.toHaveBeenCalled();
  expect(filtersOf(searchOf(fresh(searchOf(address)).address)).skills).toEqual(skills);
});

it("requires complete thousands groups and exact tenths of a toman", () => {
  expect(["۱٫۵", "٠٫١", "10,000.5", "۲۰٬۰۰۰"].map(rials)).toEqual([15, 1, 100005, 200000]);
  for (const invalid of ["1.25", "1,,000", "۳٬۲", "1 23 456", "3,456٬789", ""]) expect(rials(invalid)).toBeUndefined();
});
