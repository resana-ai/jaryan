import { Alert } from "@resana/ui/alert";
import { Button } from "@resana/ui/button";
import { EmptyState } from "@resana/ui/empty-state";
import { BellPlus, ChevronsRight, RotateCcw } from "lucide-react";
import { getTranslations } from "next-intl/server";
import { AppLink } from "@/components/app-link";
import { Intro } from "@/components/intro";
import { JobRow, SaveButton } from "@/components/job-card";
import { JobSearch } from "@/components/job-search";
import { ActiveFilters, SavedSearches } from "@/components/search-tools";
import { Pager, param } from "@/components/pager";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { addressOf, filtersOf, PAGE_SIZE, pageOf, QUERY_LIST_LIMIT, sortOf } from "@/lib/jobs";
import { pageLocale, type PageProps, rightNow, titled } from "@/lib/page";
import { ViewTabs } from "@/components/view-tabs";
import { publicDestination } from "@/lib/public-destination";
import { savedIds } from "@/lib/saved";
import { getMe } from "@/lib/session";

export const generateMetadata = titled("jobs");

export default async function JobsPage({ params, searchParams }: PageProps) {
  const locale = await pageLocale(params);
  const t = await getTranslations("jobs");
  const sp = await searchParams;
  const q = param(sp, "q")?.slice(0, 200);
  const page = pageOf(sp);
  const filters = filtersOf(sp);
  const client = await api();
  const paging = { page, page_size: PAGE_SIZE, sort: sortOf(sp) };
  const [me, saved, answer] = await Promise.all([
    getMe(),
    savedIds(),
    // Saved searches can contain thirty skills. The query endpoint accepts twenty.
    (filters.skills?.length ?? 0) > QUERY_LIST_LIMIT
      ? client.POST("/v1/jobs/search", { body: { ...paging, query: q, filters } })
      : client.GET("/v1/jobs", { params: { query: { ...paging, ...filters, q } } }),
  ]);
  const { jobs, total, facets } = unwrap(answer);
  const search = addressOf(q, filters);
  const restored = new URLSearchParams(search);
  if (page > 1) restored.set("page", String(page));
  const sort = sortOf(sp);
  if (sort) restored.set("sort", sort);
  const back = publicDestination(locale, "/jobs", restored);
  const alert = `/alerts/new${search ? `?${search}` : ""}`;
  const now = rightNow();
  return (
    <>
      <Intro scene="jobs" title={t("title")} description={t("description")} />
      <ViewTabs
        label={t("title")}
        current="here"
        items={(["here", "wider", "projects"] as const).map((value) => ({ value, label: t(`tabs.${value}`), href: { here: "/jobs", wider: "/jobs/wider", projects: "/jobs/wider?view=projects" }[value] }))}
      />
      <JobSearch cities={facets.cities ?? []}>
        {me ? <SavedSearches address={search} /> : null}
        <ActiveFilters address={search} />
        <div className="mb-4 flex min-h-10 flex-wrap items-center justify-between gap-3">
          <p aria-live="polite" className="text-sm text-muted">
            {t("count", { count: total })}
          </p>
          <Button asChild variant="outline" size="sm">
            {me ? (
              <AppLink href={alert}>
                <BellPlus aria-hidden /> {t("alert")}
              </AppLink>
            ) : (
              <a href={`/api/auth/login?returnTo=${encodeURIComponent((locale === "en" ? "/en" : "") + alert)}`}>
                <BellPlus aria-hidden /> {t("alert")}
              </a>
            )}
          </Button>
        </div>
        {jobs.length ? (
          <>
            <ul className="grid gap-3">
              {jobs.map((job) => (
                <JobRow key={job.id} job={job} now={now} action={<SaveButton id={job.id} title={job.title} saved={saved.has(job.id)} signedIn={Boolean(me)} back={back} />} />
              ))}
            </ul>
            <Pager path="/jobs" params={sp} page={page} pages={Math.min(500, Math.ceil(total / PAGE_SIZE))} />
          </>
        ) : page > 1 && total ? (
          <Alert
            title={t("pastEnd")}
            action={
              <Button asChild size="sm" variant="outline">
                <AppLink href={back}><ChevronsRight aria-hidden className="ltr:rotate-180" /> {t("firstPage")}</AppLink>
              </Button>
            }
          />
        ) : (
          <EmptyState
            product={BRAND_ID}
            art="search"
            title={search ? t("noneTitle") : t("emptyTitle")}
            description={search ? t("noneBody") : t("emptyBody")}
            actions={
              search ? (
                <Button asChild variant="outline">
                  <AppLink href="/jobs"><RotateCcw aria-hidden /> {t("startOver")}</AppLink>
                </Button>
              ) : undefined
            }
          />
        )}
      </JobSearch>
    </>
  );
}
