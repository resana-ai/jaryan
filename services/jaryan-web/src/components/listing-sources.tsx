import { ArrowUpRight, GitCompareArrows } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import type { components } from "@/lib/api/schema";
import { formatter } from "@/lib/format";
import { AppLink } from "./app-link";
import { usePay } from "./job-card";

type Source = components["schemas"]["JobSourceCard"];

export function ListingSources({ sources, out }: { sources: Source[]; out: string | undefined }) {
  const t = useTranslations("job");
  const f = formatter(useLocale());
  const pay = usePay();
  const different = (values: (string | null | undefined)[]) => new Set(values.filter(Boolean)).size > 1;
  const fields = [
    { name: t("listingPlace"), differs: different(sources.map(s => s.location)), value: (s: Source) => s.location },
    {
      name: t("listingPay"),
      differs: different(sources.map(s => s.salary_min_irr || s.salary_max_irr ? [s.salary_min_irr, s.salary_max_irr].join("/") : null)),
      value: (s: Source) => pay({ salary_min: s.salary_min_irr ?? null, salary_max: s.salary_max_irr ?? null }),
    },
    {
      name: t("listingUpdated"),
      differs: different(sources.map(s => s.processed_at?.slice(0, 16))),
      value: (s: Source) => s.processed_at && <time dateTime={s.processed_at}>{f.dateTime(s.processed_at)}</time>,
    },
    {
      name: t("listingSeen"),
      differs: false,
      value: (s: Source) => s.last_seen_at && <time dateTime={s.last_seen_at}>{f.dateTime(s.last_seen_at)}</time>,
    },
  ];
  const changes = fields.filter(field => field.differs).map(field => field.name);
  return (
    <>
      {changes.length ? (
        <p className="flex items-start gap-2 text-sm font-medium" data-comparison>
          <GitCompareArrows aria-hidden className="mt-1 size-4 shrink-0" />
          {t("listingChanges", { fields: f.list(changes) })}
        </p>
      ) : null}
      <ul className="grid min-w-0 gap-4 divide-y divide-line text-sm">
        {sources.map(source => (
          <li key={source.id} className="grid min-w-0 gap-2 pt-3 first:pt-0">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <AppLink href={`/sources/${source.source_slug}`} className="min-w-0 break-words font-medium underline underline-offset-4">
                <bdi>{source.source_name}</bdi>
              </AppLink>
              {out ? (
                <a href={`${out}?source_id=${source.id}`} target="_blank" rel="noopener noreferrer"
                  aria-label={t("openAt", { name: source.source_name })}
                  className="inline-flex min-h-10 shrink-0 items-center gap-1 text-muted hover:text-fg">
                  {t("original")} <ArrowUpRight aria-hidden className="size-4" />
                </a>
              ) : null}
            </div>
            {sources.length > 1 ? (
              <dl className="grid gap-2">
                {fields.map(field => (
                  <div key={field.name} className="flex flex-wrap justify-between gap-x-3 gap-y-1">
                    <dt className="text-muted">{field.name}</dt>
                    <dd className={field.differs ? "font-semibold" : ""}>
                      <bdi className="break-words">{field.value(source) || t("unsaid")}</bdi>
                    </dd>
                  </div>
                ))}
              </dl>
            ) : null}
          </li>
        ))}
      </ul>
    </>
  );
}
