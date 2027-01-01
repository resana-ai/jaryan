import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import SavedPage from "@/app/[locale]/(app)/saved/page";
import { MESSAGES, renderUI, translator } from "@/test/intl";

const fixture = vi.hoisted(() => ({
  locale: "en" as "en" | "fa", get: vi.fn(), pager: vi.fn(),
}));
vi.mock("@/lib/api/client", () => ({ api: async () => ({ GET: fixture.get }) }));
vi.mock("@/lib/session", () => ({ getMe: async () => null }));
vi.mock("@/components/intro", () => ({ Intro: () => null }));
vi.mock("@/components/copilot-review", () => ({ CopilotReview: () => null }));
vi.mock("@/components/job-card", () => ({
  JobRow: ({ job }: { job: { title: string } }) => <li>{job.title}</li>,
  SaveButton: () => null,
}));
vi.mock("@/i18n/navigation", () => ({ Link: "a" }));
vi.mock("next-intl/server", () => ({
  getLocale: async () => fixture.locale,
  setRequestLocale: vi.fn(),
  getTranslations: async (ns: string) => translator(ns, fixture.locale),
}));
vi.mock("./pager", async (original) => ({ ...await original<typeof import("./pager")>(), Pager: fixture.pager }));

describe.each(["en", "fa"] as const)("saved jobs in %s", (locale) => {
  const t = MESSAGES[locale];
  beforeEach(() => {
    fixture.locale = locale;
    fixture.get.mockReset();
    fixture.pager.mockReset().mockReturnValue(null);
  });

  async function visit(total: number, search: Record<string, string>) {
    fixture.get.mockImplementation(async (_path, { params: { query } }) => {
      const { offset = 0, limit = 200 } = query;
      const items = Array.from({ length: Math.max(0, Math.min(limit, total - offset)) }, (_, index) => ({
        id: String(offset + index), job_id: String(offset + index),
        status: query.status === "closed" ? "closed" : "active", saved_at: "2026-10-12T16:00:00Z",
        job: { title: `Role ${offset + index + 1}` },
      }));
      return { response: new Response(), data: { total, items } };
    });
    renderUI(await SavedPage({ params: Promise.resolve({ locale }), searchParams: Promise.resolve(search) }), locale);
    // Resolve the nested async server component with exactly what the page supplied.
    if (fixture.pager.mock.lastCall) {
      const { Pager } = await vi.importActual<typeof import("./pager")>("./pager");
      render(await Pager(fixture.pager.mock.lastCall[0]));
    }
  }

  it("links to older closed postings without carrying unrelated parameters into navigation", async () => {
    await visit(201, { status: "closed", page: "1", extra: "unused" });
    expect(screen.getByRole("link", { name: t.common.nextPage })).toHaveAttribute("href", "/saved?status=closed&page=2");
    expect(screen.getByRole("link", { name: t.saved.views.all })).toHaveAttribute("href", "/saved?status=all");
    expect(screen.queryByText("Role 201")).toBeNull();
  });

  it("shows the 201st saved job, and returns to the first filtered page", async () => {
    await visit(201, { status: "all", page: locale === "fa" ? "۲" : "2" });
    expect(screen.getByText("Role 201")).toBeVisible();
    expect(screen.queryByText("Role 1")).toBeNull();
    expect(screen.getByRole("link", { name: t.common.previousPage })).toHaveAttribute("href", "/saved?status=all");
    expect(screen.queryByRole("link", { name: t.common.nextPage })).toBeNull();
    expect(fixture.get).toHaveBeenCalledExactlyOnceWith("/v1/me/saved", {
      params: { query: { status: "all", offset: 200, limit: 200 } },
    });
  });

  it("recovers the last remaining page when its successor empties after an unsave", async () => {
    await visit(201, { page: "3" });
    expect(fixture.get.mock.calls.map(([, request]) => request.params.query.offset)).toEqual([400, 200]);
    expect(screen.getByText("Role 201")).toBeVisible();
    expect(screen.getByRole("link", { name: t.common.previousPage })).toHaveAttribute("href", "/saved");
    expect(screen.queryByText(t.saved.empty.open)).toBeNull();
  });
});
