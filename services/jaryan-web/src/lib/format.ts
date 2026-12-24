import {
  formatDate,
  formatDateTime,
  formatNumber,
  formatRelative,
  formatTime,
  type Locale,
  localizeDigits,
} from "@resana/ui/format";

/** One object with every display formatter for a locale (Persian digits, Jalali dates, Toman). */
export function formatter(locale: string) {
  const l: Locale = locale === "en" ? "en" : "fa";
  return {
    locale: l,
    number: (value: number) => formatNumber(value, l),
    /** Rials a month from the API, shown in toman: "۴۰ تا ۶۰ میلیون تومان". */
    pay: (from: number | null | undefined, to: number | null | undefined, words: { range: (from: string, to: string) => string; from: (v: string) => string; upTo: (v: string) => string }) => {
      const million = (value: number) => {
        const toman = value / 10;
        const compact = toman >= 1_000_000;
        const number = formatNumber(compact ? toman / 1_000_000 : toman, l, { maximumFractionDigits: 1 });
        return { number, unit: compact ? (l === "fa" ? "میلیون تومان" : "million toman") : l === "fa" ? "تومان" : "toman" };
      };
      if (from && to && from !== to) {
        const [a, b] = [million(from), million(to)];
        return words.range(a.unit === b.unit ? a.number : `${a.number} ${a.unit}`, `${b.number} ${b.unit}`);
      }
      const only = from ?? to;
      if (!only) return null;
      const shown = million(only);
      const value = `${shown.number} ${shown.unit}`;
      return from && to ? value : from ? words.from(value) : words.upTo(value);
    },
    date: (iso: string | null | undefined) => (iso ? formatDate(iso, l) : "—"),
    dateTime: (iso: string | null | undefined) => (iso ? formatDateTime(iso, l) : "—"),
    time: (iso: string | null | undefined) => (iso ? formatTime(iso, l) : "—"),
    /** "۳ روز پیش" */
    ago: (iso: string | null | undefined, now: number) => (iso ? formatRelative(iso, l, new Date(now)) : "—"),
    digits: (value: string | number) => localizeDigits(value, l),
    /** A short list on one line, with the comma of the language. */
    list: (items: readonly (string | null | undefined)[]) =>
      [...new Set(items.filter((item): item is string => Boolean(item)))].join(l === "fa" ? "، " : ", "),
  };
}

export type Formatter = ReturnType<typeof formatter>;
