import { expect, it, vi } from "vitest";
import { renderUI } from "@/test/intl";
import { ListingSources } from "./listing-sources";
import { SourceStatus, answered } from "./source-status";

vi.mock("@/i18n/navigation", () => ({ Link: "a" }));
vi.mock("@/lib/mutations", () => ({ saveJob: vi.fn(), unsaveJob: vi.fn() }));

const now = Date.parse("2026-12-21T12:00:00Z");
const at = "2026-12-20T12:00:00Z";
const states = ["denied", "access_expired", "region_unavailable", "needs_agreement", "not_connected", "busy", "slow", "unknown"];
const unavailable = states.map((state, i) => ({
  state, id: i ? String(i) : "jobinja", name: "Provider", count: i ? 0 : 3, fetched_at: i ? null : at,
}));

for (const locale of ["en", "fa"] as const) {
  it("explains blocked, cached and expired sources in " + locale, () => {
    const { container } = renderUI(<SourceStatus sources={unavailable} now={now} />, locale);
    expect(container.querySelector("details")).toHaveAttribute("open");
    expect(container.querySelector("time")).toHaveAttribute("datetime", at);
    expect(container).toHaveTextContent(locale === "en" ? "based in Iran" : "داخل ایران");
    expect(container).toHaveTextContent(locale === "en" ? "3 from a previous check" : "بررسی قبلی");
    expect(container).toHaveTextContent(locale === "en" ? "Access has expired" : "مهلت دسترسی");
    const reasons = [...container.querySelectorAll("li")].map(li => li.querySelector("p")?.textContent);
    expect(new Set(reasons).size).toBe(unavailable.length);
  });
  it("compares only stated fields and preserves original URLs in " + locale, () => {
    const sources = ["first", "second"].map((id, i) => ({
      id, source_slug: id, source_name: id, is_canonical: i === 0, source_url: "https://" + id + ".test/jobs",
      salary_min_irr: i ? 320000000 : 250000000, location: i ? "ونک" : "آزادی",
      processed_at: i ? new Date(now).toISOString() : at,
    }));
    const { container } = renderUI(<ListingSources sources={sources} out="/out" />, locale);
    expect(container.querySelector("[data-comparison]")).toHaveTextContent(locale === "fa" ? "حقوق ماهانه" : "Monthly pay");
    expect(container).toHaveTextContent("آزادی");
    expect(container).toHaveTextContent(locale === "fa" ? "۳۲ میلیون تومان" : "32 million toman");
    expect(container.querySelectorAll("time")).toHaveLength(2);
    expect([...container.querySelectorAll("a[target]")].map(a => a.getAttribute("href"))).toEqual(["/out?source_id=first", "/out?source_id=second"]);
  });
}
it("separates a real empty search from no service answering", () => {
  expect(unavailable.some(answered)).toBe(false);
  const checked = { id: "checked", name: "Checked", count: 0 };
  expect(answered({ ...checked, state: "no_results" })).toBe(true);
  expect(answered({ ...checked, state: "ok" })).toBe(true);
});
