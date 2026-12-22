import { Search } from "lucide-react";
import { Button } from "@resana/ui/button";
import { EmptyState } from "@resana/ui/empty-state";
import { Badge } from "@resana/ui/badge";
import { getTranslations } from "next-intl/server";
import { AppLink } from "@/components/app-link";
import { CopilotReview } from "@/components/copilot-review";
import { Intro } from "@/components/intro";
import { JobRow, SaveButton } from "@/components/job-card";
import { param } from "@/components/pager";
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

export default async function SavedPage({ params, searchParams }: PageProps) {
  const f = formatter(await pageLocale(params));
  const t = await getTranslations("saved");
  const asked = param(await searchParams, "status");
  const view = VIEWS.find((value) => value === asked) ?? "open";
  const [me, answer] = await Promise.all([getMe(), (await api()).GET("/v1/me/saved", { params: { query: { status: view } } })]);
  const { items } = unwrap(answer);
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
      <CopilotReview locale={f.locale} context={copilotContext(me?.org_id, me?.orgs)} />
    </>
  );
}
