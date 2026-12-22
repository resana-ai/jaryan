import { Alert } from "@resana/ui/alert";
import { Button } from "@resana/ui/button";
import { EmptyState } from "@resana/ui/empty-state";
import { BellPlus, BellRing, Download, Plus, Search, SlidersHorizontal } from "lucide-react";
import { getTranslations } from "next-intl/server";
import { Suspense } from "react";
import { NextSteps } from "@/components/advice";
import { AppLink } from "@/components/app-link";
import { Intro } from "@/components/intro";
import { CalendarButton, OutsideNews } from "@/components/outside";
import { param } from "@/components/pager";
import { Section } from "@/components/parts";
import { TrackerReport } from "@/components/report";
import { ReminderForm, ReminderList } from "@/components/reminders";
import { TrackerBoard } from "@/components/tracker-board";
import { CardCalendar, CardList } from "@/components/tracker-views";
import { ViewTabs } from "@/components/view-tabs";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { formatter } from "@/lib/format";
import { laneName, laneOf } from "@/lib/pipeline";
import { pageLocale, type PageProps, titled } from "@/lib/page";

export const generateMetadata = titled("tracker");
const VIEWS = ["board", "list", "calendar", "reminders", "report", "archived"] as const;
/** The views of the cards that are not archived. */
const OPEN: readonly string[] = ["board", "list", "calendar"];

async function Reminders() {
  const t = await getTranslations("reminders");
  const { items } = unwrap(await (await api()).GET("/v1/me/reminders", { params: { query: { active_only: false } } }));
  return (
    <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_22rem]">
      <Section Icon={BellRing} title={t("listTitle")} description={t("tehran")}>
        {items.length ? <ReminderList items={items} links /> : <p className="text-sm text-muted">{t("empty")}</p>}
      </Section>
      <Section Icon={BellPlus} title={t("newTitle")}>
        <ReminderForm />
      </Section>
    </div>
  );
}

export default async function TrackerPage({ params, searchParams }: PageProps) {
  const f = formatter(await pageLocale(params));
  const t = await getTranslations("tracker");
  const sp = await searchParams;
  const asked = param(sp, "view");
  const view = VIEWS.find((value) => value === asked) ?? "board";
  const list = view === "reminders" || view === "report" ? null : unwrap(await (await api()).GET("/v1/me/tracker", { params: { query: { archived: view === "archived" } } }));
  const open = OPEN.includes(view);
  const board = unwrap(await (await api()).GET("/v1/me/pipeline"));
  const full = open && list?.limit != null && list.total >= list.limit;
  const actions = (
    <>
      {full ? null : (
        <Button asChild>
          <AppLink href="/tracker/new">
            <Plus aria-hidden /> {t("add")}
          </AppLink>
        </Button>
      )}
      <Button asChild variant="outline">
        <AppLink href="/tracker/board">
          <SlidersHorizontal aria-hidden /> {t("arrange")}
        </AppLink>
      </Button>
      <CalendarButton />
      {view === "list" ? (
        <Button asChild variant="outline">
          <a href="/api/export/board" download="jaryan-board.csv">
            <Download aria-hidden /> CSV
          </a>
        </Button>
      ) : null}
    </>
  );
  return (
    <>
      <Intro scene="tracker" title={t("title")} description={t("description")} actions={actions} />
      <ViewTabs label={t("title")} current={view} items={VIEWS.map((value) => ({ value, label: t(`views.${value}`), href: value === "board" ? "/tracker" : `/tracker?view=${value}` }))} />
      {view === "reminders" ? <Reminders /> : null}
      {view === "report" ? <TrackerReport /> : null}
      {view === "board" && list ? (
        <Suspense>
          <NextSteps />
          <OutsideNews cards={list.items} />
        </Suspense>
      ) : null}
      {open && list ? (
        list.items.length ? (
          <>
            {full ? <Alert tone="warning" className="mb-4" title={t("fullTitle", { limit: f.number(list.limit ?? 0) })}>{t("fullBody")}</Alert> : null}
            <p className="mb-3 text-sm text-muted">
              {list.limit === null ? t("count", { total: f.number(list.total) }) : t("countOf", { total: f.number(list.total), limit: f.number(list.limit) })} {view === "board" ? t("how") : null}
            </p>
            {view === "board" ? <TrackerBoard cards={list.items} lanes={board.lanes} /> : null}
            {view === "list" ? <CardList cards={list.items} lanes={board.lanes} fields={board.fields} /> : null}
            {view === "calendar" ? <CardCalendar cards={list.items} asked={param(sp, "month")} /> : null}
          </>
        ) : (
          <EmptyState
            product={BRAND_ID}
            art="document"
            title={t("emptyTitle")}
            description={t("emptyBody")}
            actions={
              <Button asChild variant="outline">
                <AppLink href="/jobs"><Search aria-hidden /> {t("find")}</AppLink>
              </Button>
            }
          />
        )
      ) : null}
      {view === "archived" && list ? (
        list.items.length ? (
          <ul className="grid gap-3 sm:grid-cols-2">
            {list.items.map((card) => (
              <li key={card.id} className="rounded-card border border-line bg-surface p-5">
                <h2 className="font-semibold">
                  <AppLink href={`/tracker/${card.id}`} className="underline-offset-4 hover:underline">
                    <bdi>{card.title}</bdi>
                  </AppLink>
                </h2>
                <p className="mt-1 text-sm text-muted">{f.list([card.company_name, laneName(laneOf(card, board.lanes), t), t("archivedOn", { date: f.date(card.archived_at) })])}</p>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState product={BRAND_ID} art="inbox" title={t("archiveEmpty")} />
        )
      ) : null}
    </>
  );
}
