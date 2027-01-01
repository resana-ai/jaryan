import { Alert } from "@resana/ui/alert";
import { Button } from "@resana/ui/button";
import { Archive, ArchiveRestore, ArrowUpRight, BellRing, ClipboardList, Eye, Save } from "lucide-react";
import { getTranslations } from "next-intl/server";
import { param } from "@/components/pager";
import { NextSteps } from "@/components/advice";
import { ActionButton, ActionForm, SubmitButton } from "@/components/action-form";
import { AppLink } from "@/components/app-link";
import { CardFiles } from "@/components/card-files";
import { FollowUp } from "@/components/follow-up";
import { AreaField, DateField, SelectField, TextField } from "@/components/form-field";
import { Head } from "@/components/intro";
import { CardHelp, CardHistory, CardNews, getFacts } from "@/components/outside";
import { Disclosure, Facts, Section } from "@/components/parts";
import { OwnFieldInput } from "@/components/own-field";
import { ReminderForm, ReminderList } from "@/components/reminders";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/server";
import { formatter } from "@/lib/format";
import { webUrl } from "@/lib/jobs";
import { archiveCard, restoreCard, updateCard } from "@/lib/mutations";
import { pageLocale, recordId, type RecordProps } from "@/lib/page";
import { laneName, laneOf } from "@/lib/pipeline";

export async function generateMetadata({ params }: RecordProps) {
  const { locale } = await params;
  return { title: (await getTranslations({ locale, namespace: "tracker" }))("card") };
}

/** A moment as the day and the hour of Tehran, for two fields. */
function parts(iso: string | null) {
  if (!iso) return { day: null, time: "" };
  const local = new Date(Date.parse(iso) + 3.5 * 3_600_000).toISOString();
  return { day: local.slice(0, 10), time: local.slice(11, 16) };
}

export default async function CardPage({ params, searchParams }: RecordProps) {
  const f = formatter(await pageLocale(params));
  const id = await recordId(params);
  const t = await getTranslations("tracker");
  const client = await api();
  const [card, reminders, board, facts] = await Promise.all([
    client.GET("/v1/me/tracker/{item_id}", { params: { path: { item_id: id } } }).then(unwrap),
    client.GET("/v1/me/reminders", { params: { query: { active_only: false } } }).then(unwrap),
    client.GET("/v1/me/pipeline").then(unwrap),
    getFacts(),
  ]);
  const mine = reminders.items.filter((item) => item.tracker_item_id === id);
  const locked = card.read_only || Boolean(card.archived_at);
  const lane = laneOf(card, board.lanes);
  const link = webUrl(card.external_url);
  const interview = parts(card.interview_at);
  const next = parts(card.next_action_at);
  return (
    <>
      <Head
        back={{ label: t("title"), href: "/tracker" }}
        title={<bdi>{card.title}</bdi>}
        description={card.company_name ? <bdi>{card.company_name}</bdi> : undefined}
        actions={
          <>
            {card.job_id ? (
              <Button asChild variant="outline">
                <AppLink href={`/jobs/${card.job_id}`}><Eye aria-hidden /> {t("seeJob")}</AppLink>
              </Button>
            ) : null}
            {link ? (
              <Button asChild variant="outline">
                <a href={link} target="_blank" rel="noopener noreferrer">
                  {t("openLink")} <ArrowUpRight aria-hidden />
                </a>
              </Button>
            ) : null}
          </>
        }
      />
      {locked ? (
        <Alert className="mb-5" title={card.archived_at ? t("archivedTitle") : t("readOnlyTitle")}>
          {card.archived_at ? t("archivedOn", { date: f.date(card.archived_at) }) : t("readOnlyBody")}
          {card.archived_at ? (
            <ActionButton action={restoreCard} fields={{ id }} success={t("restored")} variant="outline" size="sm" className="mt-3">
              <ArchiveRestore aria-hidden /> {t("restore")}
            </ActionButton>
          ) : null}
        </Alert>
      ) : null}
      {locked ? null : <NextSteps card={id} />}
      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="grid gap-5">
          <Section Icon={ClipboardList} title={t("card")}>
            {locked ? (
              <Facts
                items={[
                  [t("stageLabel"), laneName(lane, t)],
                  [t("appliedAt"), f.date(card.applied_at)],
                  [t("interviewAt"), f.dateTime(card.interview_at)],
                  [t("nextAt"), f.dateTime(card.next_action_at)],
                  [t("contact"), f.list([card.contact_name, card.contact_email, card.contact_phone]) || "—"],
                  ...board.fields.map((field): [string, string] => [field.name, card.extra[field.key] ?? "—"]),
                  [t("notes"), <span key="n" className="whitespace-pre-line">{card.notes ?? "—"}</span>],
                ]}
              />
            ) : (
              // a new version is a new form: what somebody else changed is shown, not overwritten
              <ActionForm key={card.version} action={updateCard} success={t("changed")} className="grid gap-5">
                <input type="hidden" name="id" value={id} />
                <input type="hidden" name="version" value={card.version} />
                <input type="hidden" name="interview_at_saved" value={card.interview_at ?? ""} />
                <input type="hidden" name="next_action_at_saved" value={card.next_action_at ?? ""} />
                <div className="grid items-start gap-4 sm:grid-cols-2">
                  <TextField name="title" label={t("jobTitle")} required maxLength={500} defaultValue={card.title} />
                  <TextField name="company_name" label={t("company")} maxLength={255} defaultValue={card.company_name ?? ""} />
                  <SelectField name="lane" label={t("stageLabel")} defaultValue={lane.key} options={board.lanes.map((item) => ({ value: item.key, label: laneName(item, t) }))} />
                  <DateField name="applied_at" label={t("appliedAt")} defaultValue={card.applied_at} />
                  <DateField name="interview_at_day" field="interview_at" label={t("interviewAt")} defaultValue={interview.day} />
                  <TextField name="interview_at_time" label={t("interviewHour")} hint={t("tehran")} defaultValue={f.digits(interview.time)} maxLength={5} inputMode="numeric" />
                  <DateField name="next_action_at_day" field="next_action_at" label={t("nextAt")} defaultValue={next.day} />
                  <TextField name="next_action_at_time" label={t("nextHour")} hint={t("tehran")} defaultValue={f.digits(next.time)} maxLength={5} inputMode="numeric" />
                  <TextField name="contact_name" label={t("contactName")} maxLength={255} defaultValue={card.contact_name ?? ""} />
                  <TextField name="contact_email" label={t("contactEmail")} type="email" dir="ltr" maxLength={255} defaultValue={card.contact_email ?? ""} />
                  <TextField name="contact_phone" label={t("contactPhone")} dir="ltr" maxLength={50} defaultValue={card.contact_phone ?? ""} />
                  <TextField name="resume_version" label={t("resume")} maxLength={100} defaultValue={card.resume_version ?? ""} />
                  {board.fields.map((field) => (
                    <OwnFieldInput key={field.key} field={field} value={card.extra[field.key] ?? ""} />
                  ))}
                </div>
                <TextField name="tags" label={t("tags")} hint={t("commas")} maxLength={500} defaultValue={card.tags.join(f.locale === "en" ? ", " : "، ")} />
                <AreaField name="notes" label={t("notes")} rows={5} maxLength={5000} defaultValue={card.notes ?? ""} />
                <SubmitButton className="justify-self-start">
                  <Save aria-hidden /> {t("save")}
                </SubmitButton>
              </ActionForm>
            )}
          </Section>
          <CardFiles id={id} locked={locked} />
          {locked ? null : (
            <Disclosure id="follow-up" open={param(await searchParams, "write") === "follow-up"} title={t("followUp")} description={t("followUpBody")}>
              <FollowUp key={card.version} title={card.title} company={card.company_name} contact={card.contact_name} email={card.contact_email} applied={card.applied_at ? f.date(card.applied_at) : null} />
            </Disclosure>
          )}
        </div>
        <div className="grid gap-5">
          <CardNews id={id} facts={facts} />
          <div id="help" className="scroll-mt-24 empty:hidden">
            <CardHelp card={card} facts={facts} />
          </div>
          <Section Icon={BellRing} title={t("views.reminders")} description={t("remindersBody")}>
            {mine.length ? <ReminderList items={mine} /> : null}
            {locked ? null : <ReminderForm key={mine.length} card={id} />}
          </Section>
          {locked ? null : (
            <Section Icon={Archive} title={t("archive")} description={t("archiveBody")}>
              <ActionButton
                action={archiveCard}
                fields={{ id, version: String(card.version) }}
                success={t("archived")}
                variant="outline"
                className="justify-self-start"
                confirm={{ title: t("archiveTitle"), description: t("archiveBody"), label: t("archive"), tone: "danger" }}
              >
                <Archive aria-hidden /> {t("archive")}
              </ActionButton>
            </Section>
          )}
          <CardHistory id={id} />
        </div>
      </div>
    </>
  );
}
