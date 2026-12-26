import { screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { renderUI } from "@/test/intl";
import { type Wider, WiderRow } from "./wider-job";

vi.mock("@/i18n/navigation", () => ({ Link: "a" }));
vi.mock("@/lib/mutations", () => ({ saveJob: vi.fn(), unsaveJob: vi.fn() }));
const now = Date.parse("2026-12-20T12:00:00Z");
const job: Wider = {
  title: "Senior <b>React</b> Developer", company: "Fernway", place: "Europe", remote: true, type: "full_time", posted_at: "2026-12-20T09:00:00Z", pay: { min: 45, max: 60, currency: "USD", period: "hour" },
  pay_text: null, tags: ["React"], text: "Own the front end.", url: "https://remotive.example/4", sources: [{ source: "remotive", name: "Remotive", url: "https://remotive.example/4" }],
};
const row = (over: Partial<Wider> = {}, locale: "fa" | "en" = "en") => renderUI(<ul><WiderRow job={{ ...job, ...over }} now={now} /></ul>, locale).container;

it("shows the source, the date and the pay as stated, with the source's own link", () => {
  const text = row().textContent;
  for (const part of ["Senior <b>React</b> Developer", "45 – 60 USD, an hour", "Remotive", "Remote"]) expect(text).toContain(part);
  const link = screen.getByRole("link", { name: "Remotive" });
  expect(link).toHaveAttribute("href", "https://remotive.example/4");
  expect(link.getAttribute("rel")).not.toContain("nofollow");
});

it("turns toman into the words of the other pages and says when there is no date", () => {
  const text = row({ pay: { min: 40_000_000, max: 60_000_000, currency: "IRT", period: "month" }, posted_at: null }, "fa").textContent;
  expect(text).toContain("۴۰ تا ۶۰ میلیون تومان");
  expect(text).toContain("بدون تاریخ");
});

it("takes only the title, company and address along to a new card", () => {
  const { getByRole } = within(row());
  const query = new URL(getByRole("link", { name: "Add to tracker" }).getAttribute("href")!, "https://x.example").searchParams;
  expect([...query.keys()]).toEqual(["title", "company", "url"]);
});
