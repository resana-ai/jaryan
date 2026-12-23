import { Badge } from "@resana/ui/badge";
import { Button } from "@resana/ui/button";
import { ArrowUpRight, Banknote, BriefcaseBusiness, Building2, KanbanSquare, MapPin } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import type { components } from "@/lib/api/schema";
import { formatter } from "@/lib/format";
import { webUrl } from "@/lib/jobs";
import { AppLink } from "./app-link";
import { Freshness, usePay } from "./job-card";
import { OriginIcon } from "./origin-icon";

export type Wider = components["schemas"]["WiderJob"];

/** A posting that another site holds. Its text and links are shown as they came, and Jaryan stores none of it. */
export function WiderRow({ job, now }: { job: Wider; now: number }) {
  const t = useTranslations("wider");
  const terms = useTranslations("job");
  const f = formatter(useLocale());
  const toman = usePay();
  const { pay } = job;
  const amount =
    pay?.currency === "IRT"
      ? toman({ salary_min: pay.min ? Math.round(pay.min * 10) : null, salary_max: pay.max ? Math.round(pay.max * 10) : null })
      : pay && (pay.min || pay.max)
        ? `${f.list([...new Set([pay.min, pay.max])].map((value) => (value ? f.number(value) : null))).replace(/[،,] /, " – ")} ${pay.currency ?? ""}`
        : job.pay_text;
  const period = pay?.period && t.has(`period.${pay.period as "hour"}`) ? t(`period.${pay.period as "hour"}`) : null;
  const card = new URLSearchParams({ title: job.title.slice(0, 500), company: (job.company ?? "").slice(0, 255), url: job.url });
  return (
    <li className="grid gap-3 rounded-card border border-line bg-surface p-5">
      <div className="flex flex-wrap items-start gap-3">
        <OriginIcon from={job.sources.flatMap((source) => [source.name, source.url])} icon={<BriefcaseBusiness aria-hidden />} />
        <div className="min-w-0 flex-1 basis-60">
          <h2 className="text-lg font-semibold leading-relaxed">
            <a href={job.url} target="_blank" rel="noopener noreferrer" className="underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring">
              <bdi>{job.title}</bdi> <ArrowUpRight aria-hidden className="inline size-4 text-muted" />
            </a>
          </h2>
          <p className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted">
            {job.company ? (
              <span className="inline-flex items-center gap-1.5">
                <Building2 aria-hidden className="size-4 shrink-0" /> <bdi>{job.company}</bdi>
              </span>
            ) : null}
            {job.place ? (
              <span className="inline-flex items-center gap-1.5">
                <MapPin aria-hidden className="size-4 shrink-0" /> <bdi>{job.place}</bdi>
              </span>
            ) : null}
            <span className="inline-flex items-center gap-1.5">
              <Banknote aria-hidden className="size-4 shrink-0" /> {amount ? <bdi>{f.list([amount, period])}</bdi> : terms("noPay")}
            </span>
          </p>
        </div>
        <Button asChild variant="outline" size="sm">
          <AppLink href={`/tracker/new?${card}`}>
            <KanbanSquare aria-hidden /> {t("track")}
          </AppLink>
        </Button>
      </div>
      {job.text ? (
        <p dir="auto" className="line-clamp-3 break-words text-sm leading-7 text-muted">
          {job.text}
        </p>
      ) : null}
      {job.type || job.remote || job.tags.length ? (
        <ul className="flex flex-wrap gap-1.5">
          {[job.type ? (terms.has(`type.${job.type as "full_time"}`) ? terms(`type.${job.type as "full_time"}`) : t(`type.${job.type as "temporary"}`)) : null, job.remote ? terms("remote.remote") : null].filter(Boolean).map((term) => (
            <li key={term}>
              <Badge tone="outline">{term}</Badge>
            </li>
          ))}
          {job.tags.slice(0, 6).map((tag) => (
            <li key={tag}>
              <Badge>
                <bdi>{tag}</bdi>
              </Badge>
            </li>
          ))}
        </ul>
      ) : null}
      <p className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-line pt-3 text-sm text-muted">
        <span>
          {t("source")}{" "}
          {job.sources.map((source, index) => (
            <span key={source.url}>
              {index ? (f.locale === "fa" ? "، " : ", ") : null}
              <a href={webUrl(source.url)} target="_blank" rel="noopener noreferrer" className="underline underline-offset-4">
                <bdi>{source.name}</bdi>
              </a>
            </span>
          ))}
        </span>
        {job.posted_at ? <Freshness iso={job.posted_at} now={now} /> : <span>{t("noDate")}</span>}
      </p>
    </li>
  );
}
