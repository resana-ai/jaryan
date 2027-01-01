import { Search } from "lucide-react";
import { Button } from "@resana/ui/button";
import { EmptyState } from "@resana/ui/empty-state";
import { Badge } from "@resana/ui/badge";
import { toLatinDigits } from "@resana/ui/format";
import { getTranslations } from "next-intl/server";
import { AppLink } from "@/components/app-link";
import { CopilotReview } from "@/components/copilot-review";
import { Intro } from "@/components/intro";
import { JobRow, SaveButton } from "@/components/job-card";
import { Pager, param } from "@/components/pager";
import { ViewTabs } from "@/components/view-tabs";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { copilotContext } from "@/lib/copilot";
import { formatter } from "@/lib/format";
import { pageLocale, type PageProps, rightNow, titled } from "@/lib/page";
import { getMe } from "@/lib/session";

export const generateMetadata = titled("saved");
const VIEWS = ["open", "closed", "all"] as const;
const LIMIT = 200;

export default async function SavedPage({ params, searchParams }: PageProps) {
  const f = formatter(await pageLocale(params));
  const t = await getTranslations("saved");
  const query = await searchParams;
  const asked = param(query, "status");
  const view = VIEWS.find((value) => value === asked) ?? "open";
  const requested = Number(toLatinDigits(param(query, "page") ?? ""));
  let page = Number.isSafeInteger(requested) && requested > 0 && Number.isSafeInteger(requested * LIMIT) ? requested : 1;
  const client = await api();
  const load = async (number: number) => unwrap(await client.GET("/v1/me/saved", {
    params: { query: { status: view, offset: (number - 1) * LIMIT, limit: LIMIT } },
  }));
  const [me, answer] = await Promise.all([getMe(), load(page)]);
  let { items, total } = answer;
  // Removing the last item on a later page should reveal the remaining saves.
  if (total > 0 && page > Math.ceil(total / LIMIT)) {
    page = Math.ceil(total / LIMIT);
    ({ items, total } = await load(page));
  }
  const now = rightNow();
  return (
    <>
      <Intro scene="saved" title={t("title")} description={t("description")} />
      <ViewTabs label={t("title")} current={view} items={VIEWS.map((value) => ({ value, label: t(`views.${value}`), href: value === "open" ? "/saved" : `/saved?status=${value}` }))} />
      {items.length ? (
        <ul className="grid gap-3">
          {items.map((item) => (
            <JobRow
              key={item.id}
              job={item.job}
              now={now}
              action={<SaveButton id={item.job_id} title={item.job.title} saved signedIn back="/saved" />}
              note={
                <p className="flex flex-wrap items-center gap-2 text-sm text-muted">
                  {item.status === "active" ? null : <Badge tone="danger">{t("closed")}</Badge>}
                  {t("savedAt", { time: f.ago(item.saved_at, now) })}
                </p>
              }
            />
          ))}
        </ul>
      ) : (
        <EmptyState
          product={BRAND_ID}
          art="inbox"
          title={t(`empty.${view}`)}
          description={view === "closed" ? undefined : t("emptyBody")}
          actions={
            <Button asChild variant="outline">
              <AppLink href="/jobs"><Search aria-hidden /> {t("find")}</AppLink>
            </Button>
          }
        />
      )}
      <Pager path="/saved" params={view === "open" ? {} : { status: view }} page={page} pages={Math.ceil(total / LIMIT)} />
      <CopilotReview locale={f.locale} context={copilotContext(me?.org_id, me?.orgs)} />
    </>
  );
}
