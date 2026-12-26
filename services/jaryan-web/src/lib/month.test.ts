import { expect, it } from "vitest";
import { dayNumber, dayOf, monthOf } from "./month";

const now = new Date("2026-12-23T08:00:00Z"); // ۲ دی ۱۴۰۵, a Wednesday

it("shows a Jalali month from Saturday in Persian", () => {
  const month = monthOf(undefined, "fa", now);
  expect(month.title).toBe("دی ۱۴۰۵");
  expect(month.weeks[0]).toEqual([null, null, null, "2026-12-22", "2026-12-23", "2026-12-24", "2026-12-25"]);
  expect(month.weeks.flat().filter(Boolean)).toHaveLength(30);
  expect(dayNumber("2026-12-23", "fa")).toBe("۲");
  expect(monthOf(month.next, "fa", now).title).toBe("بهمن ۱۴۰۵");
  expect(monthOf(month.previous, "fa", now).title).toBe("آذر ۱۴۰۵");
});

it("shows a Gregorian month from Monday in English", () => {
  const month = monthOf("2027-02-14", "en", now);
  expect(month.title).toBe("February 2027");
  expect(month.weeks).toHaveLength(4);
  expect(month.weeks[0]?.[0]).toBe("2027-02-01");
  expect([month.previous, month.next]).toEqual(["2027-01-31", "2027-03-01"]);
});

it("falls back to this month for an address that is no day, or far away", () => {
  for (const wrong of ["tomorrow", "2026-99-99", "0001-01-01"]) expect(monthOf(wrong, "fa", now).title).toBe("دی ۱۴۰۵");
});

it("puts a late evening on the day of Tehran", () => {
  expect(dayOf("2026-12-23T20:29:00Z")).toBe("2026-12-23");
  expect(dayOf("2026-12-23T20:31:00Z")).toBe("2026-12-24");
});
