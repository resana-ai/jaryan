import { Alert } from "@resana/ui/alert";
import { Badge } from "@resana/ui/badge";
import { Button } from "@resana/ui/button";
import { RefineFor } from "@resana/ui/refine";
import { ArrowUpRight, Building2, FileText, Flag, KanbanSquare, ListChecks, LogIn, Radio, Send } from "lucide-react";
import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { ActionButton, ActionForm, SubmitButton } from "@/components/action-form";
import { AppLink } from "@/components/app-link";
import { AreaField, SelectField } from "@/components/form-field";
import { Care } from "@/components/care";
import { Head } from "@/components/intro";
import { Freshness, SaveButton, usePay } from "@/components/job-card";
import { ListingSources } from "@/components/listing-sources";
import { NotForMe } from "@/components/not-for-me";
import { Disclosure, Facts, Section } from "@/components/parts";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/server";
import { formatter } from "@/lib/format";
import { type JobCard, webUrl } from "@/lib/jobs";
import { reportJob, trackJob } from "@/lib/mutations";
import { pageLocale, recordId, type RecordProps, rightNow } from "@/lib/page";
import { savedIds } from "@/lib/saved";
import { getMe } from "@/lib/session";

const REASONS = ["scam", "wrong_info", "closed", "duplicate", "wrong_merge", "discriminatory"] as const;

const load = async (id: string) => unwrap(await (await api()).GET("/v1/jobs/{job_id}", { params: { path: { job_id: id } } }));

export async function generateMetadata({ params }: RecordProps): Promise<Metadata> {
  return { title: (await load(await recordId(params))).title };
}

function Pay({ job, none }: { job: JobCard; none: string }) {
  return <>{usePay()(job) ?? none}</>;
}

export default async function JobPage({ params }: RecordProps) {
  const f = formatter(await pageLocale(params));
  const id = await recordId(params);
  const t = await getTranslations("job");
  const [job, me, saved] = await Promise.all([load(id), getMe(), savedIds()]);
  const cards = me ? unwrap(await (await api()).GET("/v1/me/tracker")).items : [];
  const unwanted = me ? unwrap(await (await api()).GET("/v1/me/saved/dismissed")).job_ids : [];
  const card = cards.find((item) => item.job_id === id);
  const now = rightNow();
  const back = `${f.locale === "en" ? "/en" : ""}/jobs/${id}`;
  const signIn = `/api/auth/login?returnTo=${encodeURIComponent(back)}`;
  const open = job.status === "active";
  const out = webUrl(job.out_url);
  return (
    <>
      <Head
        back={{ label: t("backToJobs"), href: "/jobs" }}
        title={<bdi>{job.title}</bdi>}
        description={<bdi>{f.list([job.company ?? t("noCompany"), job.location_city])}</bdi>}
        meta={
          <span className="flex flex-wrap items-center gap-3 text-sm text-muted">
            <Freshness iso={job.published_at} now={now} />
            {open ? null : <Badge tone="danger">{t("closed")}</Badge>}
          </span>
        }
      />
      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="grid gap-5">
          {open ? null : (
            <Alert tone="warning" title={t("closedTitle")}>
              {job.closed_reason && t.has(`closedReason.${job.closed_reason}`) ? t(`closedReason.${job.closed_reason}`) : t("closedBody")}
            </Alert>
          )}
          {job.flags.includes("needs-care") || job.warnings.length ? <Care warnings={job.warnings} /> : null}
          <Section Icon={ListChecks} title={t("details")}>
            <Facts
              items={[
                [t("pay"), <Pay key="pay" job={job} none={t("noPay")} />],
                [t("employment"), job.employment_type ? t(`type.${job.employment_type}`) : t("unsaid")],
                [t("mode"), job.remote_mode ? t(`remote.${job.remote_mode}`) : t("unsaid")],
                [t("seniority"), job.seniority_level ? t(`level.${job.seniority_level}`) : t("unsaid")],
                [t("place"), <bdi key="place">{job.location ?? job.location_city ?? t("unsaid")}</bdi>],
                [t("firstSeen"), f.date(job.first_seen_at)],
              ]}
            />
            {job.skills.length ? (
              <ul aria-label={t("skills")} className="flex flex-wrap gap-1.5">
                {job.skills.map((skill) => (
                  <li key={skill}>
                    <AppLink href={`/jobs?skill=${encodeURIComponent(skill)}`} className="inline-flex min-h-8 items-center rounded-control border border-line-strong px-2.5 text-sm hover:bg-surface-2">
                      <bdi>{skill}</bdi>
                    </AppLink>
                  </li>
                ))}
              </ul>
            ) : null}
          </Section>
          <Section Icon={FileText} title={t("text")} description={job.description_mode === "full" ? undefined : t("summaryOnly")}>
            {job.description ? (
              <div dir="auto" className="whitespace-pre-line break-words text-[0.95rem] leading-8">
                {job.description}
              </div>
            ) : (
              <p className="text-sm text-muted">{t("noText")}</p>
            )}
          </Section>
          <Disclosure title={t("report")} description={t("reportBody")}>
            {me ? (
              <ActionForm action={reportJob} success={t("reported")} reset className="grid gap-4">
                <input type="hidden" name="id" value={id} />
                <SelectField name="reason" label={t("reason")} options={REASONS.map((value) => ({ value, label: t(`reasons.${value}`) }))} />
                <AreaField name="description" label={t("explain")} rows={3} maxLength={2000} />
                <RefineFor target="description" product="jaryan" surface="job_report" locale={f.locale} field={t("explain")} facts={{ job_title: job.title }} actions={["clearer", "shorten", "fix"]} />
                <label className="flex items-start gap-3 text-sm">
                  <input type="checkbox" name="anonymous" className="mt-1 size-4 accent-fg" />
                  {t("anonymous")}
                </label>
                <SubmitButton variant="outline" className="justify-self-start">
                  <Flag aria-hidden /> {t("sendReport")}
                </SubmitButton>
              </ActionForm>
            ) : (
              <Button asChild variant="outline" className="justify-self-start">
                <a href={signIn}><LogIn aria-hidden /> {t("signInToReport")}</a>
              </Button>
            )}
          </Disclosure>
        </div>
        <aside className="grid gap-5 lg:sticky lg:top-24">
          <Section Icon={Send} title={t("next")}>
            <div className="grid gap-2">
              {open && out ? (
                <Button asChild>
                  <a href={out} target="_blank" rel="noopener noreferrer">
                    {t("open")} <ArrowUpRight aria-hidden />
                  </a>
                </Button>
              ) : null}
              <SaveButton id={id} title={job.title} saved={saved.has(id)} signedIn={Boolean(me)} back={back} wide />
              {card ? (
                <Button asChild variant="outline">
                  <AppLink href={`/tracker/${card.id}`}>
                    <KanbanSquare aria-hidden /> {t("seeCard")}
                  </AppLink>
                </Button>
              ) : me ? (
                <ActionButton action={trackJob} fields={{ id, stage: "applied" }} success={t("tracked")} variant="outline">
                  <KanbanSquare aria-hidden /> {t("track")}
                </ActionButton>
              ) : (
                <Button asChild variant="outline">
                  <a href={signIn}>
                    <KanbanSquare aria-hidden /> {t("track")}
                  </a>
                </Button>
              )}
            </div>
            <p className="text-sm text-muted">{t("applyNote")}</p>
          </Section>
          {me && open && !card ? <NotForMe id={id} dismissed={unwanted.includes(id)} /> : null}
          <Section Icon={Radio} title={t("sources")} description={t("sourceCount", { count: job.source_count })}>
            <ListingSources sources={job.sources} out={out} />
          </Section>
          {job.employer ? (
            <Section Icon={Building2} title={t("employer")}>
              <Facts
                items={[
                  [t("name"), <bdi key="n">{f.locale === "en" ? (job.employer.name_en ?? job.employer.name_fa) : job.employer.name_fa}</bdi>],
                  [t("site"), job.employer.website_domain ? <bdi key="s">{job.employer.website_domain}</bdi> : t("unsaid")],
                ]}
              />
            </Section>
          ) : null}
        </aside>
      </div>
    </>
  );
}
