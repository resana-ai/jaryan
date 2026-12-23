import { Button } from "@resana/ui/button";
import { ArrowUpRight, BadgeCheck, CalendarArrowDown, CalendarClock, CalendarPlus, FileUser, HandCoins, History, LifeBuoy, ListChecks, MessagesSquare, Mic, Newspaper, Plus, RefreshCw, Scale, Send } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { connection } from "next/server";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { unwrap } from "@/lib/api/server";
import { formatter } from "@/lib/format";
import { compareOffer, linkMeeting } from "@/lib/mutations";
import { getMeetings, type Meeting, siblingAddress } from "@/lib/vaght";
import { ActionButton, ActionForm, SubmitButton } from "./action-form";
import { AppLink } from "./app-link";
import { SelectField } from "./form-field";
import { Section } from "./parts";

type Card = components["schemas"]["TrackerItemResponse"];
type Fact = components["schemas"]["Fact"];

export const getFacts = async () => unwrap(await (await api()).GET("/v1/me/outside")).items;

const same = (a: string | null | undefined, b: string) => a != null && Date.parse(a) === Date.parse(b);

/** Meetings booked in Vaght, practice in Sohbat and applications of Jooya that have no card. */
export async function OutsideNews({ cards }: { cards: Card[] }) {
  await connection();
  const t = await getTranslations("outside");
  const f = formatter(await getLocale());
  const [facts, integrations] = await Promise.all([getFacts(), (await api()).GET("/v1/me/integrations").then(unwrap)]);
  const on = new Set(integrations.filter((item) => item.enabled).map((item) => item.kind));
  const asked = on.has("vaght_meetings");
  const meetings = asked ? await getMeetings() : [];
  const practice = facts.find((fact) => fact.product === "sohbat");
  const cancelled = facts.filter((fact) => fact.state === "cancelled").slice(0, 2);
  const sent = facts.filter((fact) => fact.state === "sent").slice(0, 3);
  const open = cards.filter((card) => !card.read_only && !["rejected", "withdrawn"].includes(card.stage));
  if (meetings?.length === 0 && !practice && !sent.length && !cancelled.length) return null;
  const jooya = await siblingAddress("jooya", "/applications/");
  return (
    <div className="mb-5">
      <Section Icon={Newspaper} title={t("title")} description={t("body")}>
        <ul className="divide-y divide-line">
          {meetings === null ? <Line icon={CalendarClock}>{t("vaghtAway")}</Line> : null}
          {meetings?.map((meeting) => (
            <MeetingLine key={meeting.id} meeting={meeting} fact={facts.find((fact) => fact.ref_id === meeting.id)} cards={cards} open={open} />
          ))}
          {cancelled.map((fact) => (
            <Line key={fact.ref_id} icon={CalendarClock} note={t("from", { product: t("product.vaght"), time: f.dateTime(fact.happened_at) })}>
              {t("cancelled")} {fact.tracker_item_id ? <CardLink card={cards.find((card) => card.id === fact.tracker_item_id)} /> : null}
            </Line>
          ))}
          {sent.map((fact) => (
            <Line key={fact.ref_id} icon={Send} note={t("from", { product: t("product.jooya"), time: f.dateTime(fact.happened_at) })} href={jooya ? jooya + fact.ref_id : null} label={t("open")}>
              {t("sent")}
            </Line>
          ))}
          {practice ? (
            <Line icon={Mic} note={t("from", { product: t("product.sohbat"), time: f.dateTime(practice.happened_at) })} href={await siblingAddress("sohbat", "/practice/progress")} label={t("progress")}>
              {t("practised", { minutes: f.number(practice.minutes ?? 1) })}
            </Line>
          ) : null}
        </ul>
      </Section>
    </div>
  );
}

function CardLink({ card }: { card?: Card }) {
  return card ? (
    <AppLink href={`/tracker/${card.id}`} className="font-medium underline underline-offset-4">
      <bdi>{card.title}</bdi>
    </AppLink>
  ) : null;
}

function Line({ icon: Icon, note, href, label, children }: { icon: typeof Mic; note?: string; href?: string | null; label?: string; children: React.ReactNode }) {
  return (
    <li className="flex flex-wrap items-center gap-3 py-3 first:pt-0 last:pb-0">
      <Icon aria-hidden className="size-5 shrink-0" />
      <div className="min-w-0 flex-1 text-sm">
        <p>{children}</p>
        {note ? <p className="text-muted">{note}</p> : null}
      </div>
      {href ? (
        <Button asChild size="sm" variant="outline">
          <a href={href} target="_blank" rel="noopener noreferrer">
            {label} <ArrowUpRight aria-hidden />
          </a>
        </Button>
      ) : null}
    </li>
  );
}

async function MeetingLine({ meeting, fact, cards, open }: { meeting: Meeting; fact?: Fact; cards: Card[]; open: Card[] }) {
  const t = await getTranslations("outside");
  const f = formatter(await getLocale());
  const card = cards.find((item) => item.id === fact?.tracker_item_id);
  const settled = card && same(card.interview_at, meeting.start);
  const hidden = { booking_id: meeting.id, starts_at: meeting.start };
  return (
    <li className="grid items-center gap-3 py-3 first:pt-0 last:pb-0 md:grid-cols-[minmax(0,1fr)_auto]">
      <div className="flex min-w-0 items-start gap-3 text-sm">
        <CalendarClock aria-hidden className="mt-0.5 size-5 shrink-0" />
        <div className="min-w-0">
          <p className="font-medium">
            <bdi>{f.list([meeting.event_type_title, meeting.host_display_name])}</bdi>
          </p>
          <p className="text-muted">{t("from", { product: t("product.vaght"), time: f.dateTime(meeting.start) })}</p>
        </div>
      </div>
      {settled ? (
        <p className="flex items-center gap-2 text-sm">
          <BadgeCheck aria-hidden className="size-4" /> {t("onCard")} <CardLink card={card} />
        </p>
      ) : card ? (
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <span>
            {t("changed")} <CardLink card={card} />
          </span>
          <ActionButton action={linkMeeting} fields={{ ...hidden, id: card.id }} success={t("linked")} size="sm">
            <RefreshCw aria-hidden /> {t("update")}
          </ActionButton>
        </div>
      ) : open.length ? (
        <ActionForm action={linkMeeting} success={t("linked")} className="flex flex-wrap items-end gap-3">
          <input type="hidden" name="booking_id" value={hidden.booking_id} />
          <input type="hidden" name="starts_at" value={hidden.starts_at} />
          <SelectField name="id" label={t("which")} options={open.map((item) => ({ value: item.id, label: f.list([item.title, item.company_name]) }))} className="min-w-52" />
          <SubmitButton variant="outline">
            <CalendarPlus aria-hidden /> {t("put")}
          </SubmitButton>
        </ActionForm>
      ) : (
        <Button asChild size="sm" variant="outline">
          <AppLink href="/tracker/new"><Plus aria-hidden /> {t("newCard")}</AppLink>
        </Button>
      )}
    </li>
  );
}

/** Where to go next with one opening. Only a public posting's title is sent along, never what the person typed. */
export async function CardHelp({ card, facts }: { card: Card; facts: Fact[] }) {
  const t = await getTranslations("outside");
  const f = formatter(await getLocale());
  const practice = facts.find((fact) => fact.product === "sohbat");
  const title = card.job_id ? `?q=${encodeURIComponent(card.title.slice(0, 80))}` : null;
  const all = [
    { id: "vitrin", Icon: FileUser, href: await siblingAddress("vitrin", card.job_id ? `/tailor?job=${card.job_id}` : "/tailor") },
    { id: "sohbat", Icon: Mic, href: await siblingAddress("sohbat", "/practice"), note: practice ? t("lastPractice", { date: f.date(practice.happened_at), minutes: f.number(practice.minutes ?? 1) }) : undefined },
    { id: "shafaf", Icon: HandCoins, href: await siblingAddress("shafaf", title ? `/search${title}` : "/salaries") },
    { id: "separ", Icon: Scale, href: card.stage === "offer" ? await siblingAddress("separ", "/cases") : null },
    { id: "tajrobe", Icon: MessagesSquare, href: await siblingAddress("tajrobe", `/mentors${title ?? ""}`) },
  ] as const;
  const shown = all.filter((item) => item.href);
  if (!shown.length) return null;
  const compare = card.stage === "offer" && !card.read_only ? await siblingAddress("separ", "/offers") : null;
  return (
    <Section Icon={LifeBuoy} title={t("help")} description={t("helpBody")}>
      {compare ? (
        <ActionForm action={compareOffer} className="grid gap-2">
          <input type="hidden" name="id" value={card.id} />
          <SubmitButton variant="outline">
            <Scale aria-hidden /> {t("compare")}
          </SubmitButton>
          <p className="text-sm text-muted">{t("compareBody")}</p>
        </ActionForm>
      ) : null}
      <ul className="grid gap-1">
        {shown.map(({ id, Icon, href, ...rest }) => (
          <li key={id}>
            <a href={href ?? undefined} target="_blank" rel="noopener noreferrer" className="-mx-2 flex min-h-11 items-center gap-3 rounded-md px-2 py-2 text-sm hover:bg-surface-2 focus-visible:outline-2 focus-visible:outline-ring">
              <Icon aria-hidden className="size-5 shrink-0" />
              <span className="min-w-0 flex-1">
                <span className="block font-medium">{t(`next.${id}`)}</span>
                <span className="block text-muted">{("note" in rest && rest.note) || t(`nextBody.${id}`)}</span>
              </span>
              <ArrowUpRight aria-hidden className="size-4 shrink-0 rtl:-scale-x-100" />
            </a>
          </li>
        ))}
      </ul>
    </Section>
  );
}

const STEPS = ["interview", "interview_moved", "interview_off", "offer", "offer_off"];

/** What the employer planned, as it came through Core, and the résumé versions Vitrin made for this posting. */
export async function CardNews({ id, facts }: { id: string; facts: Fact[] }) {
  const t = await getTranslations("outside");
  const f = formatter(await getLocale());
  const mine = facts.filter((fact) => fact.tracker_item_id === id);
  const steps = mine.filter((fact) => fact.product === "core" && STEPS.includes(fact.state));
  const resumes = mine.filter((fact) => fact.product === "vitrin");
  if (!steps.length && !resumes.length) return null;
  const [practise, mentors] = await Promise.all([siblingAddress("sohbat", "/practice"), siblingAddress("tajrobe", "/mentors")]);
  return (
    <>
      {steps.length ? (
        <Section Icon={ListChecks} title={t("steps")} description={t("stepsBody")}>
          <ul className="divide-y divide-line">
            {steps.map((step) => {
              const coming = step.state === "interview" || step.state === "interview_moved";
              return (
                <li key={step.ref_id} className="grid gap-3 py-3 text-sm first:pt-0 last:pb-0">
                  <div>
                    <p className="font-medium">{t(`step.${step.state as "interview"}`)}</p>
                    {step.starts_at ? <p>{coming ? f.dateTime(step.starts_at) : t("answerBy", { date: f.dateTime(step.starts_at) })}</p> : null}
                    <p className="text-muted">{t("told", { time: f.dateTime(step.happened_at) })}</p>
                  </div>
                  {coming && (practise || mentors) ? (
                    <div className="flex flex-wrap gap-2">
                      {practise ? <Out href={practise}>{t("practiseThis")}</Out> : null}
                      {mentors ? <Out href={mentors}>{t("findMentor")}</Out> : null}
                    </div>
                  ) : null}
                </li>
              );
            })}
          </ul>
        </Section>
      ) : null}
      {resumes.length ? (
        <Section Icon={FileUser} title={t("resumes")} description={t("resumesBody")}>
          <ul className="divide-y divide-line">
            {resumes.map((fact) => (
              <li key={fact.ref_id} className="flex items-center gap-3 py-3 text-sm first:pt-0 last:pb-0">
                <FileUser aria-hidden className="size-5 shrink-0" />
                <span>
                  {t("resumeMade", { format: fact.state.replace("resume_", "").toUpperCase() })}
                  <span className="block text-muted">{f.dateTime(fact.happened_at)}</span>
                </span>
              </li>
            ))}
          </ul>
        </Section>
      ) : null}
    </>
  );
}

function Out({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <Button asChild size="sm" variant="outline">
      <a href={href} target="_blank" rel="noopener noreferrer">
        {children} <ArrowUpRight aria-hidden />
      </a>
    </Button>
  );
}

/** What happened to a card, who did it and when. */
export async function CardHistory({ id }: { id: string }) {
  const t = await getTranslations("outside");
  const stage = await getTranslations("tracker");
  const f = formatter(await getLocale());
  const steps = unwrap(await (await api()).GET("/v1/me/tracker/{item_id}/history", { params: { path: { item_id: id } } }));
  if (!steps.length) return null;
  return (
    <Section Icon={History} title={t("history")}>
      <ol className="grid gap-3 border-s border-line ps-4 text-sm">
        {steps.map((step, index) => (
          <li key={index}>
            <p className="font-medium">
              {step.kind === "stage_change" && step.to_stage ? t("kind.stage_change", { stage: step.lane ?? stage(`stage.${step.to_stage as "saved"}`) }) : t(`kind.${step.kind as "created"}`)}
            </p>
            <p className="text-muted">{f.list([t(`actor.${(step.actor ?? "user") as "user"}`), f.dateTime(step.at)])}</p>
          </li>
        ))}
      </ol>
    </Section>
  );
}

export async function CalendarButton() {
  const t = await getTranslations("outside");
  return (
    <Button asChild variant="outline">
      {/* a download from the route handler, not a page */}
      <a href="/api/calendar" download="jaryan.ics">
        <CalendarArrowDown aria-hidden /> {t("calendar")}
      </a>
    </Button>
  );
}
