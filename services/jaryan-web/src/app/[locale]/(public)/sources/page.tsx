import { Badge } from "@resana/ui/badge";
import { EmptyState } from "@resana/ui/empty-state";
import { Briefcase, Globe, Rss } from "lucide-react";
import { getTranslations } from "next-intl/server";
import { AppLink } from "@/components/app-link";
import { Intro } from "@/components/intro";
import { OriginIcon } from "@/components/origin-icon";
import { sourcesApi } from "@/lib/api/client";
import { unwrap } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { pageLocale, type PageProps, titled } from "@/lib/page";

export const generateMetadata = titled("sources");

export default async function SourcesPage({ params }: PageProps) {
  await pageLocale(params);
  const t = await getTranslations("sources");
  const sources = unwrap(await (await sourcesApi()).GET("/v1/sources"));
  return (
    <>
      <Intro scene="sources" title={t("title")} description={t("description")} />
      {sources.length ? (
        <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {sources.map((source) => (
            <li key={source.id} className="relative grid content-between gap-4 rounded-card border border-line bg-surface p-5 transition-colors hover:border-line-strong">
              <div>
                <div className="flex items-center gap-3">
                  <OriginIcon from={[source.kind, source.domain, source.slug]} icon={source.domain ? <Globe aria-hidden /> : <Rss aria-hidden />} />
                  <h2 className="min-w-0 flex-1 font-semibold">
                    <AppLink href={`/sources/${source.slug}`} className="after:absolute after:inset-0 after:rounded-card focus-visible:outline-none focus-visible:after:outline-2 focus-visible:after:outline-ring">
                      <bdi>{source.name}</bdi>
                    </AppLink>
                  </h2>
                  {source.claimed ? <Badge tone="product">{t("claimed")}</Badge> : null}
                </div>
                <p className="mt-1 text-sm text-muted">
                  {t(`kind.${source.kind}`)}
                  {source.domain || source.channel_handle ? (
                    <>
                      {" · "}
                      <bdi dir="ltr">{source.domain ?? `@${source.channel_handle}`}</bdi>
                    </>
                  ) : null}
                </p>
              </div>
              <p className="flex items-center gap-1.5 text-sm">
                <Briefcase aria-hidden className="size-4 shrink-0 text-muted" />
                {t("jobs", { count: source.active_jobs })}
              </p>
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState product={BRAND_ID} art="search" title={t("emptyTitle")} description={t("emptyBody")} />
      )}
    </>
  );
}
