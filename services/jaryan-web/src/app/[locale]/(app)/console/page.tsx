import { EmptyState } from "@resana/ui/empty-state";
import { Stat } from "@resana/ui/stat";
import { CircleCheck, Hourglass, Timer, UserRound } from "lucide-react";
import { getTranslations } from "next-intl/server";
import { notFound } from "next/navigation";
import { AppLink } from "@/components/app-link";
import { Intro } from "@/components/intro";
import { Pager, param } from "@/components/pager";
import { Status } from "@/components/status";
import { ViewTabs } from "@/components/view-tabs";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { formatter } from "@/lib/format";
import { pageOf } from "@/lib/jobs";
import { pageLocale, type PageProps, rightNow, titled } from "@/lib/page";
import { getMe } from "@/lib/session";

export const generateMetadata = titled("review");
const VIEWS = ["all", "unassigned", "mine"] as const;
const URGENCY = ["critical", "high", "medium", "low"] as const;

export default async function ReviewPage({ params, searchParams }: PageProps) {
  const f = formatter(await pageLocale(params));
  const t = await getTranslations("review");
  const reasons = await getTranslations("job.reasons");
  const me = await getMe();
  if (!me?.is_staff) notFound();
  const sp = await searchParams;
  const view = VIEWS.find((value) => value === param(sp, "view")) ?? "all";
  const urgency = URGENCY.find((value) => value === param(sp, "urgency"));
  const client = await api();
  const [queue, stats] = await Promise.all([
    client
      .GET("/v1/review/queue", { params: { query: { page: pageOf(sp), per_page: 20, unassigned: view === "unassigned", assigned_to_me: view === "mine", urgency: urgency ? [urgency] : undefined } } })
      .then(unwrap),
    client.GET("/v1/review/stats").then(unwrap),
  ]);
  const now = rightNow();
  const link = (next: { view?: string; urgency?: string }) => {
    const query = new URLSearchParams();
    if (next.view && next.view !== "all") query.set("view", next.view);
    if (next.urgency) query.set("urgency", next.urgency);
    return `/console${query.size ? `?${query}` : ""}`;
  };
  return (
    <>
      <Intro scene="review" title={t("title")} description={t("description")} />
      <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat icon={<Hourglass aria-hidden />} label={t("waiting")} value={f.number(stats.total_pending)} />
        <Stat icon={<UserRound aria-hidden />} label={t("mine")} value={f.number(stats.assigned_to_me)} />
        <Stat icon={<CircleCheck aria-hidden />} label={t("today")} value={f.number(stats.daily_reviews_completed)} />
        <Stat icon={<Timer aria-hidden />} label={t("average")} value={stats.avg_resolution_time_hours === null ? "—" : f.number(Math.round(stats.avg_resolution_time_hours))} unit={stats.avg_resolution_time_hours === null ? undefined : t("hours")} />
      </div>
      <ViewTabs label={t("title")} current={view} items={VIEWS.map((value) => ({ value, label: t(`views.${value}`), href: link({ view: value, urgency }) }))} />
      <nav aria-label={t("urgency")} className="mb-5 flex flex-wrap gap-2">
        {[undefined, ...URGENCY].map((value) => (
          <AppLink
            key={value ?? "any"}
            href={link({ view, urgency: value })}
            aria-current={value === urgency ? "true" : undefined}
            className="inline-flex min-h-9 items-center gap-1.5 rounded-control border border-line-strong px-3 text-sm hover:bg-surface-2 aria-[current=true]:border-fg aria-[current=true]:bg-fg aria-[current=true]:text-bg"
          >
            {value ? t(`level.${value}`) : t("anyUrgency")}
            {value ? <span className="tabular-nums">{f.number(stats[`${value}_urgency`])}</span> : null}
          </AppLink>
        ))}
      </nav>
      {queue.items.length ? (
        <>
          <ul className="grid gap-3">
            {queue.items.map((item) => (
              <li key={item.review_id} className="relative grid gap-3 rounded-card border border-line bg-surface p-5 transition-colors hover:border-line-strong">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <h2 className="font-semibold">
                      <AppLink href={`/console/${item.job_id}`} className="after:absolute after:inset-0 after:rounded-card focus-visible:outline-none focus-visible:after:outline-2 focus-visible:after:outline-ring">
                        <bdi>{item.job_title}</bdi>
                      </AppLink>
                    </h2>
                    <p className="text-sm text-muted">{f.list([item.job_company, item.job_location])}</p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Status value={item.urgency_level} />
                    <Status value={item.current_status} />
                  </div>
                </div>
                <p className="text-sm text-muted">
                  {item.reports_count
                    ? t("reported", { count: item.reports_count, reasons: f.list(item.report_reasons.map((reason) => reasons(reason))) })
                    : t("scored", { score: f.number(Math.round(item.job_scam_score * 100)) })}
                  {" · "}
                  {f.ago(item.created_at, now)}
                  {item.assigned_to === me.id ? ` · ${t("withMe")}` : item.assigned_to ? ` · ${t("withColleague")}` : null}
                </p>
              </li>
            ))}
          </ul>
          <Pager path="/console" params={sp} page={queue.page} pages={queue.pages} />
        </>
      ) : (
        <EmptyState product={BRAND_ID} art="inbox" title={t("emptyTitle")} description={view === "all" && !urgency ? t("emptyBody") : t("emptyFilter")} />
      )}
    </>
  );
}
