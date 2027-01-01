import { Badge } from "@resana/ui/badge";
import { Button } from "@resana/ui/button";
import { Banknote, Bookmark, BookmarkCheck, BriefcaseBusiness, Building2, Clock, MapPin, Radio, TriangleAlert } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { saveJob, unsaveJob } from "@/lib/mutations";
import { formatter } from "@/lib/format";
import { freshness, type JobCard as Job } from "@/lib/jobs";
import { ActionButton } from "./action-form";
import { AppLink } from "./app-link";
import { OriginIcon } from "./origin-icon";

/** "۴۰ تا ۶۰ میلیون تومان", or what to say when the posting gives no pay. */
export function usePay() {
  const t = useTranslations("job");
  const f = formatter(useLocale());
  return (job: Pick<Job, "salary_min" | "salary_max">) =>
    f.pay(job.salary_min, job.salary_max, {
      range: (from, to) => t("payRange", { from, to }),
      from: (value) => t("payFrom", { value }),
      upTo: (value) => t("payUpTo", { value }),
    });
}

/** When it was published, in words; new ones and old ones stand out. */
export function Freshness({ iso, now }: { iso: string; now: number }) {
  const t = useTranslations("job");
  const f = formatter(useLocale());
  const age = freshness(iso, now);
  return (
    <span className="inline-flex flex-wrap items-center gap-1.5">
      <Clock aria-hidden className="size-4 shrink-0" />
      <time dateTime={iso} title={f.dateTime(iso)}>
        {f.ago(iso, now)}
      </time>
      {age === "new" ? <Badge tone="product">{t("fresh")}</Badge> : null}
      {age === "old" ? <Badge tone="warning">{t("old")}</Badge> : null}
    </span>
  );
}

/** Saves a posting or takes it back; without an account it leads to the sign-in page and back here. */
export function SaveButton({ id, title, saved, signedIn, back, wide = false }: { id: string; title: string; saved: boolean; signedIn: boolean; back: string; wide?: boolean }) {
  const t = useTranslations("job");
  const label = saved ? t("unsave") : t("save");
  const Icon = saved ? BookmarkCheck : Bookmark;
  const look = { variant: "outline", size: wide ? "md" : "sm", "aria-label": `${label}: ${title}` } as const;
  if (!signedIn) {
    return (
      <Button asChild {...look}>
        <a href={`/api/auth/login?returnTo=${encodeURIComponent(back)}`}>
          <Icon aria-hidden /> {label}
        </a>
      </Button>
    );
  }
  return (
    <ActionButton key={String(saved)} action={saved ? unsaveJob : saveJob} fields={{ id }} success={saved ? t("unsaved") : t("saved")} {...look}>
      <Icon aria-hidden /> {label}
    </ActionButton>
  );
}

export function JobRow({ job, now, action, note }: { job: Job; now: number; action?: ReactNode; note?: ReactNode }) {
  const t = useTranslations("job");
  const f = formatter(useLocale());
  const pay = usePay()(job);
  const terms = [
    job.employment_type && t(`type.${job.employment_type}`),
    job.seniority_level && t(`level.${job.seniority_level}`),
    job.remote_mode && job.remote_mode !== "onsite" ? t(`remote.${job.remote_mode}`) : null,
  ].filter(Boolean);
  const names = f.list(job.sources.map((source) => source.source_name));
  return (
    <li className="grid min-w-0 grid-cols-1 gap-3 rounded-card border border-line bg-surface p-4 wrap-anywhere transition-colors hover:border-line-strong sm:p-5">
      <div className="grid min-w-0 grid-cols-[auto_minmax(0,1fr)] items-start gap-3 sm:grid-cols-[auto_minmax(0,1fr)_auto]">
        <OriginIcon from={job.sources.flatMap((source) => [source.source_slug, source.source_url])} icon={<BriefcaseBusiness aria-hidden />} />
        <div className="min-w-0 flex-1">
          <h2 className="text-lg font-semibold leading-relaxed">
            <AppLink href={`/jobs/${job.id}`} className="underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring">
              <bdi>{job.title}</bdi>
            </AppLink>
          </h2>
          <p className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted">
            <span className="inline-flex min-w-0 max-w-full items-center gap-1.5">
              <Building2 aria-hidden className="size-4 shrink-0" />
              <bdi>{job.company ?? t("noCompany")}</bdi>
            </span>
            {job.location_city ? (
              <span className="inline-flex min-w-0 max-w-full items-center gap-1.5">
                <MapPin aria-hidden className="size-4 shrink-0" />
                <bdi>{job.location_city}</bdi>
              </span>
            ) : null}
            <span className="inline-flex min-w-0 max-w-full items-center gap-1.5">
              <Banknote aria-hidden className="size-4 shrink-0" />
              {pay ?? t("noPay")}
            </span>
          </p>
        </div>
        {action ? <div className="col-start-2 min-w-0 justify-self-start sm:col-start-3">{action}</div> : null}
      </div>
      {job.flags.includes("needs-care") ? (
        <p className="flex items-start gap-2 rounded-control bg-warning-soft px-3 py-2 text-sm text-warning-fg">
          <TriangleAlert aria-hidden className="mt-0.5 size-4 shrink-0" />
          {t("careShort")}
        </p>
      ) : null}
      {terms.length || job.skills.length ? (
        <ul className="flex flex-wrap gap-1.5">
          {terms.map((term) => (
            <li key={term} className="min-w-0 max-w-full">
              <Badge tone="outline" className="h-auto min-h-[1.375rem] max-w-full whitespace-normal">{term}</Badge>
            </li>
          ))}
          {job.skills.slice(0, 6).map((skill) => (
            <li key={skill} className="min-w-0 max-w-full">
              <Badge className="h-auto min-h-[1.375rem] max-w-full whitespace-normal">
                <bdi className="min-w-0">{skill}</bdi>
              </Badge>
            </li>
          ))}
        </ul>
      ) : null}
      {note}
      <p className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-line pt-3 text-sm text-muted">
        <span className="inline-flex min-w-0 items-center gap-1.5">
          <Radio aria-hidden className="size-4 shrink-0" />
          {names ? t("from", { names }) : t("noSource")}
        </span>
        <Freshness iso={job.published_at} now={now} />
      </p>
    </li>
  );
}
