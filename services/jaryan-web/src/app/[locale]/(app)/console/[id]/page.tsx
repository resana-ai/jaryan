import { Alert } from "@resana/ui/alert";
import { ArrowUpRight, Check, FileText, Flag, Gavel, Hand } from "lucide-react";
import { getTranslations } from "next-intl/server";
import { notFound } from "next/navigation";
import { ActionButton, ActionForm, SubmitButton } from "@/components/action-form";
import { AreaField } from "@/components/form-field";
import { Head } from "@/components/intro";
import { Facts, Section } from "@/components/parts";
import { Status } from "@/components/status";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/server";
import { formatter } from "@/lib/format";
import { webUrl } from "@/lib/jobs";
import { decideReview, takeReview } from "@/lib/mutations";
import { pageLocale, recordId, type RecordProps, rightNow } from "@/lib/page";
import { getMe } from "@/lib/session";

const ACTIONS = ["approve", "reject_close", "reject_hide", "need_info", "escalate"] as const;

export async function generateMetadata({ params }: RecordProps) {
  const { locale } = await params;
  return { title: (await getTranslations({ locale, namespace: "review" }))("one") };
}

export default async function ReviewItemPage({ params }: RecordProps) {
  const f = formatter(await pageLocale(params));
  const id = await recordId(params);
  const t = await getTranslations("review");
  const job = await getTranslations("job");
  const me = await getMe();
  if (!me?.is_staff) notFound();
  const item = unwrap(await (await api()).GET("/v1/review/queue/{job_id}", { params: { path: { job_id: id } } }));
  const mine = item.assigned_to === me.id;
  const now = rightNow();
  return (
    <>
      <Head
        back={{ label: t("title"), href: "/console" }}
        title={<bdi>{item.job_title}</bdi>}
        description={f.list([item.job_company, item.job_location])}
        meta={
          <>
            <Status value={item.urgency_level} />
            <Status value={item.current_status} />
          </>
        }
      />
      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_24rem]">
        <div className="grid gap-5">
          <Section Icon={Flag} title={t("reports")} description={item.reports_count ? t("reportCount", { count: item.reports_count }) : t("noReports")}>
            {item.reports.length ? (
              <ul className="divide-y divide-line">
                {item.reports.map((report) => (
                  <li key={report.id} className="py-3 first:pt-0 last:pb-0">
                    <p className="flex flex-wrap justify-between gap-3 text-sm">
                      <span className="font-medium">{job(`reasons.${report.reason}`)}</span>
                      <span className="text-muted">{f.ago(report.created_at, now)}</span>
                    </p>
                    {report.description ? <p dir="auto" className="mt-1 whitespace-pre-line break-words text-sm text-muted">{report.description}</p> : null}
                  </li>
                ))}
              </ul>
            ) : null}
          </Section>
          <Section Icon={FileText} title={t("posting")}>
            <Facts
              items={[
                [t("score"), t("percent", { value: f.number(Math.round(item.job_scam_score * 100)) })],
                [t("state"), t.has(`jobStatus.${item.job_status}`) ? t(`jobStatus.${item.job_status}`) : item.job_status],
                [t("published"), f.dateTime(item.job_published_at)],
                [t("sourceCount"), f.number(item.job_source_count)],
              ]}
            />
            {item.job_description ? (
              <div dir="auto" className="max-h-96 overflow-y-auto whitespace-pre-line break-words rounded-control bg-surface-2 p-4 text-sm leading-7" tabIndex={0} role="region" aria-label={t("posting")}>
                {item.job_description}
              </div>
            ) : null}
            <ul className="grid gap-1">
              {item.job_source_urls.map((raw) => {
                const url = webUrl(raw);
                return url ? (
                  <li key={raw}>
                    <a href={url} target="_blank" rel="noopener noreferrer" dir="ltr" className="inline-flex max-w-full items-center gap-1 text-sm underline underline-offset-4">
                      <span className="truncate">{url}</span> <ArrowUpRight aria-hidden className="size-4 shrink-0" />
                    </a>
                  </li>
                ) : null;
              })}
            </ul>
          </Section>
        </div>
        <Section Icon={Gavel} title={t("decision")} description={mine ? t("decisionBody") : item.assigned_to ? t("withColleagueBody") : t("takeBody")}>
          {item.notes ? <Alert title={t("notes")}>{item.notes}</Alert> : null}
          {item.escalation_notes ? <Alert tone="warning" title={t("escalation")}>{item.escalation_notes}</Alert> : null}
          {mine ? (
            <ActionForm action={decideReview} success={t("decided")} className="grid gap-4">
              <input type="hidden" name="id" value={id} />
              <fieldset className="grid gap-2">
                <legend className="mb-2 text-sm font-medium">{t("choose")}</legend>
                {ACTIONS.map((value) => (
                  <label key={value} className="flex cursor-pointer items-start gap-3 rounded-control border border-line p-3 has-checked:border-fg">
                    <input type="radio" name="action" value={value} required className="mt-1 size-4 accent-fg" />
                    <span>
                      <span className="block text-sm font-medium">{t(`action.${value}`)}</span>
                      <span className="text-sm text-muted">{t(`actionHelp.${value}`)}</span>
                    </span>
                  </label>
                ))}
              </fieldset>
              <AreaField name="reason" label={t("reason")} hint={t("reasonHint")} rows={3} required minLength={5} maxLength={2000} />
              <AreaField name="escalation_notes" label={t("escalationNotes")} rows={2} maxLength={2000} />
              <SubmitButton className="justify-self-start">
                <Check aria-hidden /> {t("decide")}
              </SubmitButton>
            </ActionForm>
          ) : (
            <ActionButton
              action={takeReview}
              fields={{ id, take_over: String(Boolean(item.assigned_to)) }}
              success={t("taken")}
              className="justify-self-start"
              confirm={item.assigned_to ? { title: t("takeOver"), description: t("takeOverBody"), label: t("takeOver") } : undefined}
            >
              <Hand aria-hidden /> {item.assigned_to ? t("takeOver") : t("take")}
            </ActionButton>
          )}
        </Section>
      </div>
    </>
  );
}
