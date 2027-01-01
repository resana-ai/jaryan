import { fireEvent } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import CardPage from "@/app/[locale]/(app)/tracker/[id]/page";
import { formatter } from "@/lib/format";
import { updateCard } from "@/lib/mutations";
import { MESSAGES, renderUI, translator } from "@/test/intl";

const fixture = vi.hoisted(() => ({ get: vi.fn(), patch: vi.fn(), locale: "en" as "en" | "fa" }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
vi.mock("next-intl/server", () => ({
  getLocale: async () => fixture.locale,
  setRequestLocale: vi.fn(),
  getTranslations: async (ns: string) => translator(ns, fixture.locale),
}));
vi.mock("@/i18n/navigation", () => ({ Link: "a", redirect: vi.fn() }));
vi.mock("@/lib/session", () => ({ getMe: vi.fn() }));
vi.mock("@/lib/api/client", () => ({ api: async () => ({ GET: fixture.get, PATCH: fixture.patch }) }));
vi.mock("@/components/advice", () => ({ NextSteps: () => null }));
vi.mock("@/components/intro", () => ({ Head: () => null }));
vi.mock("@/components/card-files", () => ({ CardFiles: () => null }));
vi.mock("@/components/follow-up", () => ({ FollowUp: () => null }));
vi.mock("@/components/reminders", () => ({ ReminderForm: () => null, ReminderList: () => null }));
vi.mock("@/components/outside", () => ({ CardHelp: () => null, CardHistory: () => null, CardNews: () => null, getFacts: async () => [] }));

const id = "10000000-0000-4000-8000-000000000001";
const card = {
  id, version: 7, title: "Designer", tags: [], stage: "interview", lane: null, applied_at: "2027-01-01",
  interview_at: "2027-12-31T20:32:57.125Z", next_action_at: "2028-01-01T08:30:21Z", extra: { rate: "1500.25" },
};
const board = {
  lanes: [{ key: "interview", name: "Interview", stage: "interview" }],
  fields: [{ key: "rate", name: "Rate", kind: "number" }],
};

describe.each(["en", "fa"] as const)("reopening a card in %s", (locale) => {
  const f = formatter(locale);
  beforeEach(() => {
    fixture.locale = locale;
    const response = { ok: true, status: 200 };
    fixture.get.mockImplementation(async (path: string) => ({
      response, data: path.endsWith("/pipeline") ? board : path.endsWith("/reminders") ? { items: [] } : card,
    }));
    fixture.patch.mockReset().mockResolvedValue({ response, data: card });
  });

  async function edit() {
    const page = await CardPage({ params: Promise.resolve({ locale, id }), searchParams: Promise.resolve({}) });
    const { container } = renderUI(page, locale);
    return container.querySelector<HTMLTextAreaElement>('[name="notes"]')!.form!;
  }

  it("omits untouched instants from a notes update even across Tehran midnight", async () => {
    const form = await edit();
    const data = new FormData(form);
    expect(data.get("interview_at_day")).toBe("2028-01-01");
    expect(data.get("interview_at_time")).toBe(f.digits("00:02"));
    expect(data.get("next_action_at_time")).toBe(f.digits("12:00"));
    data.set("notes", "Prepare a case study");
    expect(await updateCard(data)).toMatchObject({ ok: true });
    const body = fixture.patch.mock.lastCall![1].body;
    expect(body).toMatchObject({ notes: "Prepare a case study", version: 7 });
    expect(body).not.toHaveProperty("interview_at");
    expect(body).not.toHaveProperty("next_action_at");
  });

  it("still sends explicit changes and clears", async () => {
    const form = await edit();
    const data = new FormData(form);
    data.set("interview_at_time", f.digits("9:45"));
    data.set("next_action_at_day", "");
    await updateCard(data);
    expect(fixture.patch.mock.lastCall![1].body).toMatchObject({
      interview_at: "2028-01-01T09:45:00+03:30", next_action_at: null,
    });
  });

  it("keeps localized decimal digits and the precision of a large value", async () => {
    const form = await edit();
    const input = form.querySelector('[name="extra.rate"]')!;
    for (const [raw, stored] of [["۱٬۲۳۴٫۵۰", "1234.50"], ["-١٢٫٣", "-12.3"], ["9,007,199,254,740,993.01", "9007199254740993.01"], ["۰", "0"]] as const) {
      fireEvent.change(input, { target: { value: raw } });
      expect(await updateCard(new FormData(form))).toMatchObject({ ok: true });
      expect(fixture.patch.mock.lastCall![1].body.extra).toEqual({ rate: stored });
    }
    fireEvent.change(input, { target: { value: "" } });
    await updateCard(new FormData(form));
    expect(fixture.patch.mock.lastCall![1].body.extra).toEqual({});
  });

  it("does not turn a malformed decimal into a different number", async () => {
    const form = await edit();
    for (const value of ["۱۲,۵", "1 2", "۲٬۳۴", "۴٫۵٫۶", "1,234.5,6"]) {
      const data = new FormData(form);
      data.set("extra.rate", value);
      expect(await updateCard(data)).toMatchObject({
        ok: false, error: { status: 422, title: MESSAGES[locale].errors.invalid, fields: { "extra.rate": expect.any(String) } },
      });
    }
    expect(fixture.patch).not.toHaveBeenCalled();
  });
});
