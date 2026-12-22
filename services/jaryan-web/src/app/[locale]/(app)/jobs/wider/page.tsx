import { Alert } from "@resana/ui/alert";
import { Button } from "@resana/ui/button";
import { EmptyState } from "@resana/ui/empty-state";
import { Search, SlidersHorizontal } from "lucide-react";
import { getTranslations } from "next-intl/server";
import { SelectField, TextField } from "@/components/form-field";
import { Intro } from "@/components/intro";
import { param } from "@/components/pager";
import { answered, SourceStatus } from "@/components/source-status";
import { Section } from "@/components/parts";
import { ViewTabs } from "@/components/view-tabs";
import { WiderRow } from "@/components/wider-job";
import { AppLink } from "@/components/app-link";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { latin } from "@/lib/form";
import { SENIORITY } from "@/lib/jobs";
import { pageLocale, type PageProps, rightNow, titled } from "@/lib/page";

export const generateMetadata = titled("wider");
const KINDS = ["full_time", "part_time", "contract", "temporary", "internship", "volunteer"] as const;
const DAYS = ["1", "3", "7", "14", "30"] as const;
const FIELDS = ["q", "place", "company", "skill", "type", "level", "days", "pay", "remote", "live"] as const;
const box = "size-4 accent-fg";

/** Postings and projects of other sites, through Core's one search. The form is a plain one: the address is the search. */
export default async function WiderJobsPage({ params, searchParams }: PageProps) {
  await pageLocale(params);
  const t = await getTranslations("wider");
  const jobs = await getTranslations("jobs");
  const terms = await getTranslations("job");
  const filters = await getTranslations("filters");
  const sp = await searchParams;
  const projects = param(sp, "view") === "projects";
  const given = Object.fromEntries(FIELDS.map((name) => [name, param(sp, name)?.trim().slice(0, 100) ?? ""])) as Record<(typeof FIELDS)[number], string>;
  const asked = FIELDS.some((name) => given[name]);
  const pay = Number(latin(given.pay).replace(/[٬,\s]/g, ""));
  const query = {
    q: given.q || undefined,
    place: given.place || undefined,
    company: given.company || undefined,
    skill: given.skill.split(/[،,]/).map((word) => word.trim()).filter(Boolean).slice(0, 5),
    type: KINDS.find((value) => value === given.type),
    level: SENIORITY.find((value) => value === given.level),
    days: (Number(DAYS.find((value) => value === given.days)) || 0) as 0,
    pay_from: Number.isSafeInteger(pay) && pay > 0 ? pay : undefined,
    remote: given.remote === "on",
    live: given.live === "on",
    projects,
  };
  const answer = await (await api()).GET("/v1/wider-jobs", { params: { query } });
  const refused = answer.response.status === 422;
  const away = answer.response.status === 503;
  const found = refused || away ? null : unwrap(answer);
  const now = rightNow();
  const incomplete = !found?.sources.some(answered) && !found?.items.length;
  const any = { value: "", label: filters("anyTime") };
  return (
    <>
      <Intro scene="jobs" title={t("title")} description={t("description")} />
      <ViewTabs
        label={t("title")}
        current={projects ? "projects" : "wider"}
        items={[
          { value: "here", label: jobs("tabs.here"), href: "/jobs" },
          { value: "wider", label: jobs("tabs.wider"), href: "/jobs/wider" },
          { value: "projects", label: jobs("tabs.projects"), href: "/jobs/wider?view=projects" },
        ]}
      />
      <div className="grid items-start gap-6 lg:grid-cols-[20rem_minmax(0,1fr)]">
        <Section Icon={SlidersHorizontal} title={filters("title")}>
          <form key={JSON.stringify([given, projects])} className="grid gap-4">
            {projects ? <input type="hidden" name="view" value="projects" /> : null}
            <TextField name="q" label={projects ? t("projectWords") : t("words")} defaultValue={given.q} maxLength={100} type="search" />
            <TextField name="skill" label={filters("skill")} hint={t("skillHint")} defaultValue={given.skill} maxLength={100} />
            <TextField name="pay" label={projects ? t("budget") : t("payFrom")} hint={t("payHint")} defaultValue={given.pay} inputMode="numeric" maxLength={16} />
            {projects ? null : (
              <>
                <TextField name="place" label={t("place")} defaultValue={given.place} maxLength={80} />
                <TextField name="company" label={filters("company")} defaultValue={given.company} maxLength={80} />
                <SelectField name="type" label={filters("type")} defaultValue={given.type} options={[{ value: "", label: t("any") }, ...KINDS.map((value) => ({ value, label: value === "temporary" || value === "volunteer" ? t(`type.${value}`) : terms(`type.${value}`) }))]} />
                <SelectField name="level" label={filters("level")} defaultValue={given.level} options={[{ value: "", label: t("any") }, ...SENIORITY.map((value) => ({ value, label: terms(`level.${value}`) }))]} />
              </>
            )}
            <SelectField name="days" label={filters("within")} defaultValue={given.days} options={[any, ...DAYS.map((value) => ({ value, label: t("days", { count: Number(value) }) }))]} />
            {projects ? null : (
              <label className="flex items-center gap-3 text-sm">
                <input type="checkbox" name="remote" defaultChecked={query.remote} className={box} /> {t("remoteOnly")}
              </label>
            )}
            <label className="flex items-start gap-3 text-sm">
              <input type="checkbox" name="live" defaultChecked={query.live} className={`${box} mt-1`} />
              <span>
                {t("live")}
                <span className="block text-muted">{t("liveHint")}</span>
              </span>
            </label>
            <Button type="submit">
              <Search aria-hidden /> {t("go")}
            </Button>
          </form>
        </Section>
        <section aria-label={filters("results")} className="grid min-w-0 gap-3">
          {refused ? <Alert tone="warning" title={t("refusedTitle")}>{t("refusedBody")}</Alert> : null}
          {away ? <Alert tone="warning" title={t("awayTitle")}>{t("awayBody")}</Alert> : null}
          {found && !found.ready ? <EmptyState product={BRAND_ID} art="search" title={t("offTitle")} description={t("offBody")} actions={<Button asChild variant="outline"><AppLink href="/jobs"><Search aria-hidden /> {jobs("tabs.here")}</AppLink></Button>} /> : null}
          {found?.ready ? (
            <>
              <SourceStatus sources={found.sources} now={now} />
              {!incomplete ? <p className="text-sm text-muted">{found.total > found.items.length ? t("shown", { shown: found.items.length, total: found.total }) : jobs("count", { count: found.total })}</p> : null}
              {found.items.length ? (
                <ul className="grid gap-3">
                  {found.items.map((job) => (
                    <WiderRow key={job.url} job={job} now={now} />
                  ))}
                </ul>
              ) : (
                <EmptyState product={BRAND_ID} art="search" title={incomplete ? t("unchecked") : jobs("noneTitle")} description={incomplete ? t("uncheckedBody") : asked ? t("noneBody") : t("waitingBody")} />
              )}
            </>
          ) : null}
        </section>
      </div>
    </>
  );
}
