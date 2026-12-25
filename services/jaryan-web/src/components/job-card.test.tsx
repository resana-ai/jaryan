import { screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { JobCard } from "@/lib/jobs";
import { renderUI } from "@/test/intl";
import { JobRow, SaveButton } from "./job-card";

vi.mock("@/i18n/navigation", () => ({ Link: "a" }));
vi.mock("@/lib/mutations", () => ({ saveJob: vi.fn(), unsaveJob: vi.fn() }));

const now = Date.parse("2026-12-20T12:00:00Z");
const source = { id: "s1", source_slug: "karbin", source_name: "کاربین", source_url: "https://k.example/1", is_canonical: true };
const job: JobCard = {
  id: "j1", title: "حسابدار ارشد", company: null, employer_id: null, location_city: "کرج", is_remote: false, remote_mode: "hybrid", employment_type: "full_time", seniority_level: "senior",
  salary_min: 400_000_000, salary_max: 600_000_000, salary_currency: "IRR", skills: ["Excel"], published_at: "2026-12-20T09:00:00Z", first_seen_at: "2026-12-20T09:00:00Z",
  source_count: 2, flags: [], url: "", sources: [source, { ...source, id: "s2", source_name: "کانال فرصت" }],
};
const row = (over: Partial<JobCard>, locale: "fa" | "en" = "fa") => renderUI(<ul><JobRow job={{ ...job, ...over }} now={now} /></ul>, locale).container;

it("shows where a posting comes from, how fresh it is and its pay in toman", () => {
  const text = row({}).textContent;
  for (const part of ["کاربین، کانال فرصت", "جدید", "۴۰ تا ۶۰ میلیون تومان", "نام شرکت نوشته نشده", "ترکیبی", "ارشد"]) expect(text).toContain(part);
  expect(text).not.toContain("نشانه‌های مشکوک");
});

it("warns about a suspicious posting and marks an old one", () => {
  const text = row({ flags: ["needs-care"], published_at: "2026-10-01T09:00:00Z", salary_min: null, salary_max: null }, "en").textContent;
  for (const part of ["suspicious", "Old", "Pay not stated"]) expect(text).toContain(part);
});

it("sends people without an account to the sign-in page and back", () => {
  renderUI(<SaveButton id="j1" title="حسابدار" saved={false} signedIn={false} back="/jobs?q=a" />);
  expect(screen.getByRole("link")).toHaveAttribute("href", "/api/auth/login?returnTo=%2Fjobs%3Fq%3Da");
});
