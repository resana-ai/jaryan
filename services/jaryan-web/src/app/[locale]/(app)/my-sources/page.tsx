import { Button } from "@resana/ui/button";
import { EmptyState } from "@resana/ui/empty-state";
import { PageHeader } from "@resana/ui/page-header";
import { LogOut, Radio, Search } from "lucide-react";
import { getTranslations } from "next-intl/server";
import { ActionForm, SubmitButton } from "@/components/action-form";
import { AppLink } from "@/components/app-link";
import { AreaField } from "@/components/form-field";
import { Disclosure, Facts, Section } from "@/components/parts";
import { Status } from "@/components/status";
import { sourcesApi } from "@/lib/api/client";
import { optional, unwrap } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { formatter } from "@/lib/format";
import { withdrawSource } from "@/lib/mutations";
import { pageLocale, type PageProps, titled } from "@/lib/page";

export const generateMetadata = titled("mySources");

export default async function MySourcesPage({ params }: PageProps) {
  const f = formatter(await pageLocale(params));
  const t = await getTranslations("mySources");
  const names = await getTranslations("sources");
  const client = await sourcesApi();
  const sources = await Promise.all(
    unwrap(await client.GET("/v1/sources/mine")).map(async (source) => ({
      source,
      left:
        source.status === "opted_out"
          ? optional(await client.GET("/v1/sources/{source_id}/opt-out/status", { params: { path: { source_id: source.id } } }))
          : null,
    })),
  );
  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader title={t("title")} description={t("description")} />
      {sources.length ? (
        <div className="grid gap-5">
          {sources.map(({ source, left }) => (
            <Section Icon={Radio} key={source.id} title={<bdi>{source.name}</bdi>} actions={<Status value={source.status} />}>
              <Facts
                items={[
                  [names("address"), <bdi key="a" dir="ltr">{source.domain ?? `@${source.channel_handle}`}</bdi>],
                  [names("openJobs"), f.number(source.active_jobs)],
                ]}
              />
              {left ? (
                <p className="text-sm text-muted">{t("left", { time: f.dateTime(left.completed_at), count: left.jobs_closed })}</p>
              ) : (
                <Disclosure title={t("leave")} description={t("leaveBody")}>
                  <ActionForm action={withdrawSource} success={t("leftDone")} className="grid gap-4">
                    <input type="hidden" name="id" value={source.id} />
                    <AreaField name="reason" label={t("reason")} rows={2} maxLength={2000} />
                    <label className="flex items-start gap-3 text-sm">
                      <input type="checkbox" name="sure" required className="mt-1 size-4 accent-fg" />
                      {t("sure")}
                    </label>
                    <SubmitButton variant="danger" className="justify-self-start">
                      <LogOut aria-hidden /> {t("leave")}
                    </SubmitButton>
                  </ActionForm>
                </Disclosure>
              )}
            </Section>
          ))}
        </div>
      ) : (
        <EmptyState
          product={BRAND_ID}
          art="search"
          title={t("emptyTitle")}
          description={t("emptyBody")}
          actions={
            <Button asChild variant="outline">
              <AppLink href="/sources"><Search aria-hidden /> {t("find")}</AppLink>
            </Button>
          }
        />
      )}
    </div>
  );
}
