import { EmptyState } from "@resana/ui/empty-state";
import { PageHeader } from "@resana/ui/page-header";
import { Power, Radio, Save, Trash2 } from "lucide-react";
import { getTranslations } from "next-intl/server";
import { notFound } from "next/navigation";
import { ActionButton, ActionForm, SubmitButton } from "@/components/action-form";
import { AreaField, NumberField, TextField } from "@/components/form-field";
import { param } from "@/components/pager";
import { Disclosure, Facts, Section } from "@/components/parts";
import { SourceForm } from "@/components/source-form";
import { Status } from "@/components/status";
import { env } from "@/lib/env";
import { ViewTabs } from "@/components/view-tabs";
import { api, sourcesApi } from "@/lib/api/client";
import { unwrap } from "@/lib/api/server";
import type { components } from "@/lib/api/sources";
import { BRAND_ID } from "@/lib/constants";
import { formatter } from "@/lib/format";
import { removeSource, setPolicy, updateSource } from "@/lib/mutations";
import { pageLocale, type PageProps, rightNow, titled } from "@/lib/page";
import { getMe } from "@/lib/session";

export const generateMetadata = titled("ops");
const VIEWS = ["all", "pending_review", "active", "paused", "opted_out"] as const;
const FLAGS = ["robots_allowed", "redistribution", "display_full_text"] as const;

type Source = components["schemas"]["SourceView"];

async function Policy({ source }: { source: Source }) {
  const t = await getTranslations("ops");
  const { policy } = source;
  return (
    <ActionForm key={policy?.tos_reviewed_at} action={setPolicy} success={t("policySaved")} className="grid gap-4">
      <input type="hidden" name="id" value={source.id} />
      <input type="hidden" name="allowed_access_modes" value={source.access_mode} />
      {FLAGS.map((name) => (
        <label key={name} className="flex items-start gap-3 text-sm">
          <input type="checkbox" name={name} defaultChecked={policy?.[name]} className="mt-1 size-4 accent-fg" />
          <span>
            <span className="block font-medium">{t(`flag.${name}`)}</span>
            <span className="text-muted">{t(`flagHelp.${name}`)}</span>
          </span>
        </label>
      ))}
      <NumberField name="requests_per_minute" label={t("pace")} min={1} max={60} defaultValue={policy?.requests_per_minute ?? 10} />
      {/* never ticked beforehand: it says that somebody read the terms now */}
      <label className="flex items-start gap-3 text-sm">
        <input type="checkbox" name="tos_reviewed" className="mt-1 size-4 accent-fg" />
        <span>
          <span className="block font-medium">{t("terms")}</span>
          <span className="text-muted">{t("termsHelp")}</span>
        </span>
      </label>
      <SubmitButton variant="outline" className="justify-self-start">
        <Save aria-hidden /> {t("savePolicy")}
      </SubmitButton>
    </ActionForm>
  );
}

export default async function OpsSourcesPage({ params, searchParams }: PageProps) {
  const f = formatter(await pageLocale(params));
  const t = await getTranslations("ops");
  const names = await getTranslations("sources");
  const me = await getMe();
  if (!me?.is_staff) notFound();
  const asked = param(await searchParams, "status");
  const view = VIEWS.find((value) => value === asked) ?? "all";
  const [sources, numbers] = await Promise.all([
    (await sourcesApi()).GET("/v1/ops/sources", { params: { query: { status: view === "all" ? undefined : view, limit: 200 } } }).then(unwrap),
    (await api()).GET("/v1/sources/stats").then(unwrap),
  ]);
  const now = rightNow();
  return (
    <>
      <PageHeader title={t("title")} description={t("description")} />
      <div className="mb-6">
        <Disclosure title={t("add")} description={t("addBody")}>
          <SourceForm telegram={env().TELEGRAM_CHANNELS === "on"} />
        </Disclosure>
      </div>
      <ViewTabs label={t("title")} current={view} items={VIEWS.map((value) => ({ value, label: t(`views.${value}`), href: value === "all" ? "/console/sources" : `/console/sources?status=${value}` }))} />
      {sources.length ? (
        <div className="grid items-start gap-4 xl:grid-cols-2">
          {sources.map((source) => {
            const count = numbers.find((row) => row.id === source.id);
            const gone = source.status === "opted_out";
            return (
              <Section Icon={Radio} key={source.id} title={<bdi>{source.name}</bdi>} description={<bdi dir="ltr">{source.domain ?? (source.channel_handle ? `@${source.channel_handle}` : source.slug)}</bdi>} actions={<Status value={source.status} />}>
                <Facts
                  items={[
                    [t("kind"), names(`kind.${source.kind}`)],
                    [t("access"), t(`mode.${source.access_mode}`)],
                    [t("openJobs"), f.number(count?.active_jobs ?? 0)],
                    [t("queue"), t("queueValue", { waiting: f.number(count?.waiting_postings ?? 0), failed: f.number(count?.failed_postings ?? 0) })],
                    [t("read"), source.last_fetched_at ? f.ago(source.last_fetched_at, now) : t("never")],
                    [t("reviewed"), source.policy?.tos_reviewed_at ? f.date(source.policy.tos_reviewed_at) : t("never")],
                    [t("owner"), source.claimed ? names("claimed") : t("noOwner")],
                  ]}
                />
                {source.last_error ? (
                  <p className="break-words rounded-control bg-warning-soft px-3 py-2 text-sm text-warning-fg">
                    {t("error")} <bdi dir="ltr">{source.last_error}</bdi>
                  </p>
                ) : null}
                {gone ? null : (
                  <>
                    <div className="flex flex-wrap gap-2">
                      <ActionButton
                        key={source.status}
                        action={updateSource}
                        fields={{ id: source.id, status: source.status === "active" ? "paused" : "active" }}
                        success={source.status === "active" ? t("pausedDone") : t("activeDone")}
                        size="sm"
                        variant={source.status === "active" ? "outline" : "primary"}
                        aria-label={`${source.status === "active" ? t("pause") : t("activate")}: ${source.name}`}
                      >
                        <Power aria-hidden /> {source.status === "active" ? t("pause") : t("activate")}
                      </ActionButton>
                    </div>
                    <Disclosure title={t("policy")} description={t("policyBody")}>
                      <Policy source={source} />
                    </Disclosure>
                    <Disclosure title={t("edit")}>
                      <ActionForm action={updateSource} success={t("edited")} className="grid gap-4">
                        <input type="hidden" name="id" value={source.id} />
                        <TextField name="name" label={t("name")} required maxLength={255} defaultValue={source.name} />
                        <TextField name="url" label={t("url")} type="url" required dir="ltr" maxLength={1000} defaultValue={source.url} />
                        <SubmitButton variant="outline" className="justify-self-start">
                          <Save aria-hidden /> {t("saveEdit")}
                        </SubmitButton>
                      </ActionForm>
                    </Disclosure>
                    <Disclosure title={t("remove")} description={t("removeBody")}>
                      <ActionForm action={removeSource} success={t("removed")} className="grid gap-4">
                        <input type="hidden" name="id" value={source.id} />
                        <AreaField name="reason" label={t("reason")} rows={2} required maxLength={2000} />
                        <SubmitButton variant="danger" className="justify-self-start">
                          <Trash2 aria-hidden /> {t("remove")}
                        </SubmitButton>
                      </ActionForm>
                    </Disclosure>
                  </>
                )}
              </Section>
            );
          })}
        </div>
      ) : (
        <EmptyState product={BRAND_ID} art="search" title={t("emptyTitle")} />
      )}
    </>
  );
}
