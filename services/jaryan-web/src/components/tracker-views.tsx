import { Badge } from "@resana/ui/badge";
import { Button } from "@resana/ui/button";
import { CalendarClock, ChevronLeft, ChevronRight, ListTodo } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { formatter } from "@/lib/format";
import { dayNumber, dayOf, monthOf } from "@/lib/month";
import { type Lane, laneName, laneOf, type OwnField } from "@/lib/pipeline";
import { AppLink } from "./app-link";
import type { Card } from "./tracker-board";

const soon = (card: Card) => [card.next_action_at, card.interview_at].filter((at): at is string => Boolean(at)).sort()[0] ?? "9999";

/** Every card on one line, the ones with something to do first. */
export async function CardList({ cards, lanes, fields }: { cards: Card[]; lanes: Lane[]; fields: OwnField[] }) {
  const t = await getTranslations("tracker");
  const f = formatter(await getLocale());
  const shown = (field: OwnField, value: string) => (field.kind === "date" ? f.date(value) : field.kind === "number" ? f.number(Number(value)) : value);
  return (
    <ul className="divide-y divide-line rounded-card border border-line bg-surface">
      {[...cards].sort((a, b) => soon(a).localeCompare(soon(b))).map((card) => {
        const lane = laneOf(card, lanes);
        const own = fields.filter((field) => field.kind !== "link" && card.extra[field.key]);
        return (
          <li key={card.id} className="grid items-center gap-x-5 gap-y-2 p-4 text-sm md:grid-cols-[minmax(0,1fr)_10rem_15rem]">
            <div className="min-w-0">
              <AppLink href={`/tracker/${card.id}`} className="font-medium underline-offset-4 hover:underline">
                <bdi>{card.title}</bdi>
              </AppLink>
              {card.company_name ? <p className="text-muted"><bdi>{card.company_name}</bdi></p> : null}
              {own.length ? <p className="text-muted">{f.list(own.map((field) => `${field.name}: ${shown(field, card.extra[field.key] ?? "")}`))}</p> : null}
            </div>
            <Badge tone={lane.tone} className="justify-self-start">{laneName(lane, t)}</Badge>
            <div className="grid gap-1">
              {card.interview_at ? <Moment icon={CalendarClock}>{t("interviewOn", { date: f.dateTime(card.interview_at) })}</Moment> : null}
              {card.next_action_at ? <Moment icon={ListTodo}>{t("nextOn", { date: f.dateTime(card.next_action_at) })}</Moment> : null}
              {!card.interview_at && !card.next_action_at ? <span className="text-muted">{t("noDate")}</span> : null}
            </div>
          </li>
        );
      })}
    </ul>
  );
}

function Moment({ icon: Icon, children }: { icon: typeof ListTodo; children: React.ReactNode }) {
  return (
    <span className="flex items-center gap-1.5">
      <Icon aria-hidden className="size-4 shrink-0" /> {children}
    </span>
  );
}

/** Interviews and next steps on the days of a month: a grid, and a plain list on a phone. */
export async function CardCalendar({ cards, asked }: { cards: Card[]; asked?: string }) {
  const t = await getTranslations("tracker");
  const locale = await getLocale();
  const f = formatter(locale);
  const month = monthOf(asked, locale);
  const days = new Map<string, { card: Card; at: string; kind: "interview" | "next" }[]>();
  for (const card of cards)
    for (const [kind, at] of [["interview", card.interview_at], ["next", card.next_action_at]] as const)
      if (at) days.set(dayOf(at), [...(days.get(dayOf(at)) ?? []), { card, at, kind }].sort((a, b) => a.at.localeCompare(b.at)));
  const all = month.weeks.flat().filter((day): day is string => Boolean(day));
  const busy = all.filter((day) => days.has(day));
  const Entry = ({ card, at, kind }: { card: Card; at: string; kind: "interview" | "next" }) => (
    <AppLink href={`/tracker/${card.id}`} className="block rounded-md bg-surface-2 px-2 py-1 text-xs underline-offset-4 hover:underline">
      <span className="block text-muted">{f.list([t(`kind.${kind}`), f.time(at)])}</span>
      <bdi className="line-clamp-2 font-medium">{card.title}</bdi>
    </AppLink>
  );
  const turn = (day: string, label: string, Icon: typeof ChevronLeft) => (
    <Button asChild variant="outline" size="icon">
      <AppLink href={`/tracker?view=calendar&month=${day}`} aria-label={label}>
        <Icon aria-hidden className="ltr:rotate-180" />
      </AppLink>
    </Button>
  );
  return (
    <section aria-label={month.title}>
      <div className="mb-4 flex items-center gap-3">
        {turn(month.previous, t("monthBefore"), ChevronRight)}
        <h2 className="min-w-36 text-center font-semibold">{month.title}</h2>
        {turn(month.next, t("monthAfter"), ChevronLeft)}
      </div>
      {busy.length ? null : <p className="mb-4 text-sm text-muted">{t("monthEmpty")}</p>}
      <table className="w-full table-fixed border-separate border-spacing-1 max-sm:hidden">
        <thead>
          <tr>
            {month.weeks[1]?.map((day) => (
              <th key={day} scope="col" className="pb-1 text-start text-xs font-medium text-muted">
                {new Intl.DateTimeFormat(locale === "fa" ? "fa-IR" : "en-GB", { weekday: "long", timeZone: "UTC" }).format(Date.parse(`${day}T00:00:00Z`))}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {month.weeks.map((week, n) => (
            <tr key={n}>
              {week.map((day, m) => (
                <td key={m} className={`h-24 rounded-md align-top ${day ? "border border-line bg-surface p-1.5" : ""} ${day === month.today ? "border-fg" : ""}`}>
                  {day ? (
                    <>
                      <span className={`mb-1 block text-xs tabular-nums ${day === month.today ? "font-bold" : "text-muted"}`}>
                        {dayNumber(day, locale)} {day === month.today ? t("today") : null}
                      </span>
                      <div className="grid gap-1">{days.get(day)?.map((entry) => <Entry key={entry.card.id + entry.kind} {...entry} />)}</div>
                    </>
                  ) : null}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <ul className="grid gap-4 sm:hidden">
        {busy.map((day) => (
          <li key={day}>
            <h3 className="mb-2 text-sm font-semibold">{f.date(day)}</h3>
            <div className="grid gap-1.5">{days.get(day)?.map((entry) => <Entry key={entry.card.id + entry.kind} {...entry} />)}</div>
          </li>
        ))}
      </ul>
    </section>
  );
}
