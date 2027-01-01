import { beforeEach, describe, expect, it, vi } from "vitest";
import { MESSAGES, translator } from "@/test/intl";
import { createReminder, moveReminder, updateCard } from "./mutations";

const fixture = vi.hoisted(() => ({
  locale: "en" as "en" | "fa",
  save: vi.fn(),
  refresh: vi.fn(),
}));
vi.mock("next/cache", () => ({ refresh: fixture.refresh }));
vi.mock("next-intl/server", () => ({
  getLocale: async () => fixture.locale,
  getTranslations: async (name: string) => translator(name, fixture.locale),
}));
vi.mock("@/i18n/navigation", () => ({ redirect: vi.fn() }));
vi.mock("./session", () => ({ getMe: vi.fn() }));
vi.mock("./api/client", () => ({ api: async () => ({ POST: fixture.save, PATCH: fixture.save }) }));

function fields(values: Record<string, string>) {
  const data = new FormData();
  for (const [key, value] of Object.entries(values)) data.set(key, value);
  return data;
}

describe.each(["en", "fa"] as const)("planning a follow-up in %s", (locale) => {
  const dayMessage = locale === "en" ? "Choose a day for this time." : "برای این ساعت یک روز انتخاب کنید.";
  const timeMessage = locale === "en" ? "Enter a time from 00:00 to 23:59." : "ساعتی بین ۰۰:۰۰ تا ۲۳:۵۹ بنویسید.";
  const time = locale === "en" ? "9:15" : "۹:۱۵";
  const invalid = (errors: Record<string, string>) => ({
    ok: false, error: { status: 422, title: MESSAGES[locale].errors.invalid, fields: errors },
  });

  beforeEach(() => {
    fixture.locale = locale;
    fixture.save.mockReset().mockResolvedValue({ data: {}, response: new Response() });
    fixture.refresh.mockClear();
  });

  it("does not announce a move when the day is blank and lets the person correct the same form", async () => {
    const data = fields({ id: "rem-8", scheduled_at_day: "" });
    expect(await moveReminder(data)).toEqual(invalid({ scheduled_at: dayMessage }));
    data.set("scheduled_at_time", time);
    expect(await moveReminder(data)).toEqual(invalid({ scheduled_at: dayMessage }));
    expect(fixture.save).not.toHaveBeenCalled();
    expect(fixture.refresh).not.toHaveBeenCalled();
    data.set("scheduled_at_day", "2031-01-03");
    expect(await moveReminder(data)).toMatchObject({ ok: true });
    expect(fixture.save).toHaveBeenCalledExactlyOnceWith("/v1/me/reminders/{reminder_id}", {
      params: { path: { reminder_id: "rem-8" } },
      body: { scheduled_at: "2031-01-03T09:15:00+03:30" },
    });
  });

  it("rejects malformed reminder hours before creating a reminder and keeps the day-only default", async () => {
    const data = fields({ title: "Review offer", scheduled_at_time: time });
    expect(await createReminder(data)).toEqual(invalid({ scheduled_at: dayMessage }));
    data.set("scheduled_at_day", "2031-01-03");
    for (const value of ["24:00", "9:60", "۱٬:۱۵", "1 :30"]) {
      data.set("scheduled_at_time", value);
      expect(await createReminder(data)).toEqual(invalid({ scheduled_at_time: timeMessage }));
    }
    expect(fixture.save).not.toHaveBeenCalled();
    data.set("scheduled_at_time", "");
    expect(await createReminder(data)).toMatchObject({ ok: true });
    expect(fixture.save.mock.lastCall![1].body.scheduled_at).toBe("2031-01-03T09:00:00+03:30");
  });

  it("keeps the entire card unsaved when an interview or next action is missing a day", async () => {
    const data = fields({ id: "card-8", version: "3", notes: "Discuss offer", interview_at_time: time, next_action_at_time: time });
    expect(await updateCard(data)).toEqual(invalid({ interview_at: dayMessage, next_action_at: dayMessage }));
    data.set("interview_at_day", "2031-01-02");
    data.set("interview_at_time", "۱:۶۰");
    data.set("next_action_at_day", "2031-01-03");
    expect(await updateCard(data)).toEqual(invalid({ interview_at_time: timeMessage }));
    expect(fixture.save).not.toHaveBeenCalled();
    data.set("interview_at_time", "٠:٠٥");
    expect(await updateCard(data)).toMatchObject({ ok: true });
    expect(fixture.save.mock.lastCall![1].body).toMatchObject({
      version: 3, notes: "Discuss offer", interview_at: "2031-01-02T00:05:00+03:30", next_action_at: "2031-01-03T09:15:00+03:30",
    });
  });

  it("allows clearing a saved day with its original Tehran time but never discards a newly typed hour", async () => {
    const data = fields({ id: "card-8", version: "3", interview_at_saved: "2030-12-31T20:45:30Z", interview_at_day: "" });
    data.set("interview_at_time", time);
    expect(await updateCard(data)).toEqual(invalid({ interview_at: dayMessage }));
    expect(fixture.save).not.toHaveBeenCalled();
    data.set("interview_at_time", "۰۰:۱۵");
    expect(await updateCard(data)).toMatchObject({ ok: true });
    expect(fixture.save.mock.lastCall![1].body.interview_at).toBeNull();
  });
});
