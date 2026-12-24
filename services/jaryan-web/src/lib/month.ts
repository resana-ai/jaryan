import { isoToJalali, JALALI_MONTHS_FA, jalaliMonthLength, jalaliToIso, todayIsoInTehran } from "@resana/ui/jalali";
import { localizeDigits } from "@resana/ui/format";

const DAY = 86_400_000;
const iso = (ms: number) => new Date(ms).toISOString().slice(0, 10);
const at = (day: string) => Date.parse(`${day}T00:00:00Z`);

/** The day a moment falls on in Tehran, which has had no summer time since 2022. */
export const dayOf = (moment: string) => iso(Date.parse(moment) + 3.5 * 3_600_000);

/** The month around a day: Jalali weeks from Saturday in Persian, Gregorian weeks from Monday in English. */
export function monthOf(asked: string | undefined, locale: string, now = new Date()) {
  const real = asked && /^\d{4}-\d\d-\d\d$/.test(asked) && !Number.isNaN(at(asked)) && Math.abs(at(asked) - now.getTime()) < 3650 * DAY;
  const day = real ? asked : todayIsoInTehran(now);
  const fa = locale === "fa";
  let first: string, length: number, title: string;
  if (fa) {
    const { jy, jm } = isoToJalali(day);
    first = jalaliToIso(jy, jm, 1);
    length = jalaliMonthLength(jy, jm);
    title = `${JALALI_MONTHS_FA[jm - 1]} ${localizeDigits(jy, "fa")}`;
  } else {
    first = `${day.slice(0, 7)}-01`;
    length = new Date(Date.UTC(Number(day.slice(0, 4)), Number(day.slice(5, 7)), 0)).getUTCDate();
    title = new Intl.DateTimeFormat("en-GB", { month: "long", year: "numeric", timeZone: "UTC" }).format(at(first));
  }
  const lead = (new Date(at(first)).getUTCDay() + (fa ? 1 : 6)) % 7;
  const cells: (string | null)[] = [...Array<null>(lead).fill(null), ...Array.from({ length }, (_, n) => iso(at(first) + n * DAY))];
  while (cells.length % 7) cells.push(null);
  return {
    title,
    weeks: Array.from({ length: cells.length / 7 }, (_, n) => cells.slice(n * 7, n * 7 + 7)),
    previous: iso(at(first) - DAY),
    next: iso(at(first) + length * DAY),
    today: todayIsoInTehran(now),
  };
}

/** The number of a day in the calendar of the language. */
export const dayNumber = (day: string, locale: string) => (locale === "fa" ? localizeDigits(isoToJalali(day).jd, "fa") : String(Number(day.slice(8))));
