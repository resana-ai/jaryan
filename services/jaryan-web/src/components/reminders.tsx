import { Bell, CalendarClock, Trash2 } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import type { components } from "@/lib/api/schema";
import { formatter } from "@/lib/format";
import { createReminder, deleteReminder, moveReminder } from "@/lib/mutations";
import { ActionButton, ActionForm, SubmitButton } from "./action-form";
import { AppLink } from "./app-link";
import { DateField, SelectField, TextField } from "./form-field";
import { Status } from "./status";

type Reminder = components["schemas"]["ReminderResponse"];

export function ReminderList({ items, links = false }: { items: Reminder[]; links?: boolean }) {
  const t = useTranslations("reminders");
  const f = formatter(useLocale());
  return (
    <ul className="divide-y divide-line">
      {items.map((item) => (
        <li key={item.id} className="grid gap-3 py-4 first:pt-0 last:pb-0">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <p className="font-medium">
                {links && item.tracker_item_id ? (
                  <AppLink href={`/tracker/${item.tracker_item_id}`} className="underline-offset-4 hover:underline">
                    <bdi>{item.title}</bdi>
                  </AppLink>
                ) : (
                  <bdi>{item.title}</bdi>
                )}
              </p>
              {item.message ? <p className="text-sm text-muted">{item.message}</p> : null}
              <p className="mt-1 text-sm text-muted">
                {f.dateTime(item.scheduled_at)} · {t(`channel.${item.channel}`)}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <Status value={item.status} />
              <ActionButton
                action={deleteReminder}
                fields={{ id: item.id }}
                success={t("deleted")}
                variant="ghost"
                size="sm"
                aria-label={`${t("delete")}: ${item.title}`}
                confirm={{ title: t("deleteTitle"), description: item.title, label: t("delete"), tone: "danger" }}
              >
                <Trash2 aria-hidden />
              </ActionButton>
            </div>
          </div>
          {item.status === "sent" ? null : (
            <details>
              <summary className="cursor-pointer text-sm underline underline-offset-4">{t("reschedule")}</summary>
              <ActionForm action={moveReminder} success={t("moved")} className="mt-3 flex flex-wrap items-end gap-3">
                <input type="hidden" name="id" value={item.id} />
                <When />
                <SubmitButton size="sm" variant="outline">
                  <CalendarClock aria-hidden /> {t("reschedule")}
                </SubmitButton>
              </ActionForm>
            </details>
          )}
        </li>
      ))}
    </ul>
  );
}

function When() {
  const t = useTranslations("reminders");
  return (
    <>
      <DateField name="scheduled_at_day" field="scheduled_at" label={t("day")} className="min-w-44 flex-1" />
      <TextField name="scheduled_at_time" label={t("hour")} placeholder={t("hourHint")} maxLength={5} inputMode="numeric" className="w-28" />
    </>
  );
}

export function ReminderForm({ card }: { card?: string }) {
  const t = useTranslations("reminders");
  return (
    <ActionForm action={createReminder} success={t("created")} reset className="grid gap-4">
      {card ? <input type="hidden" name="card" value={card} /> : null}
      <TextField name="title" label={t("title")} required={!card} maxLength={255} placeholder={t("titleHint")} />
      <div className="flex flex-wrap items-start gap-3">
        <When />
      </div>
      <SelectField name="channel" label={t("where")} options={(["in_app", "email"] as const).map((value) => ({ value, label: t(`channel.${value}`) }))} />
      <SubmitButton variant="outline" className="justify-self-start">
        <Bell aria-hidden /> {t("create")}
      </SubmitButton>
    </ActionForm>
  );
}
