"use client";

import { Input } from "@resana/ui/input";
import { SectionTitle } from "@resana/ui/section-title";
import { Bell } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useMemo, useState } from "react";
import { formatter } from "@/lib/format";
import { createAlert, previewAlert, updateAlert } from "@/lib/mutations";
import { ActionForm, SubmitButton, useDebounced } from "./action-form";
import { AppLink } from "./app-link";
import { FilterFields, type Suggestion } from "./filter-fields";
import { SelectField, TextField } from "./form-field";

export const FREQUENCIES = ["instant", "daily", "weekly"] as const;
export const WEEK = ["saturday", "sunday", "monday", "tuesday", "wednesday", "thursday", "friday"] as const;

export interface AlertValues {
  id?: string;
  name?: string;
  address: string;
  frequency: string;
  channels: string[];
  daily_hour: string;
  weekly_day: string;
  negative_titles: string;
  negative_employers: string;
}

/** A search that keeps looking. The count beside it is what the last seven days would have brought. */
export function AlertForm({ initial, cities }: { initial: AlertValues; cities: Suggestion[] }) {
  const t = useTranslations("alerts");
  const f = formatter(useLocale());
  const [address, setAddress] = useState(initial.address);
  const [frequency, setFrequency] = useState(initial.frequency);
  const [day, setDay] = useState(initial.weekly_day);
  const [hour, setHour] = useState(f.digits(initial.daily_hour));
  const [titles, setTitles] = useState(initial.negative_titles);
  const [employers, setEmployers] = useState(initial.negative_employers);
  const [channels, setChannels] = useState(initial.channels);
  const criteria = useMemo(() => ({ address, titles, employers }), [address, titles, employers]);
  const asked = useDebounced(criteria, 400);
  const [preview, setPreview] = useState<{ criteria: typeof criteria; count: number | null } | null>(null);
  useEffect(() => {
    let current = true;
    previewAlert(asked.address, asked.titles, asked.employers)
      .catch(() => null)
      .then((count) => {
        if (current) setPreview({ criteria: asked, count });
      });
    return () => {
      current = false;
    };
  }, [asked]);
  const params = new URLSearchParams(address);
  const counting = preview?.criteria !== criteria;
  const write = (next: URLSearchParams) => {
    next.delete("sort");
    setAddress(next.toString());
  };
  return (
    <ActionForm action={initial.id ? updateAlert : createAlert} success={initial.id ? t("changed") : t("created")} className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_20rem]">
      <input type="hidden" name="address" value={address} />
      {initial.id ? <input type="hidden" name="id" value={initial.id} /> : null}
      <div className="grid gap-5 rounded-card border border-line bg-surface p-5 sm:p-6">
        <SectionTitle className="font-semibold">{t("what")}</SectionTitle>
        <label className="grid gap-2 text-sm font-medium">
          {t("words")}
          <Input
            value={params.get("q") ?? ""}
            maxLength={200}
            placeholder={t("wordsHint")}
            onChange={(event) => {
              const next = new URLSearchParams(address);
              if (event.target.value) next.set("q", event.target.value);
              else next.delete("q");
              write(next);
            }}
          />
        </label>
        <FilterFields address={params} cities={cities} onChange={write} />
        <div className="grid gap-5 sm:grid-cols-2">
          <TextField name="negative_titles" label={t("notTitles")} hint={t("commas")} value={titles} onChange={e => setTitles(e.target.value)} maxLength={300} />
          <TextField name="negative_employers" label={t("notEmployers")} hint={t("commas")} value={employers} onChange={e => setEmployers(e.target.value)} maxLength={300} />
        </div>
      </div>
      <div className="grid gap-5 rounded-card border border-line bg-surface p-5 sm:p-6 lg:sticky lg:top-24">
        <div aria-live="polite" className="rounded-control bg-surface-2 p-4">
          <p className="text-sm text-muted">{t("previewLabel")}</p>
          <p data-estimate className="mt-1 text-2xl font-semibold">{counting ? "…" : preview?.count == null ? "—" : f.number(preview.count)}</p>
          <p className="mt-1 text-sm text-muted">
            {counting ? t("counting") : preview?.count == null ? t("previewFailed") : preview.count === 0 ? t("previewNone") : preview.count > 100 ? t("previewMany") : t("previewNote")}
          </p>
        </div>
        <TextField name="name" label={t("name")} hint={t("nameHint")} defaultValue={initial.name} maxLength={80} />
        <SelectField name="frequency" label={t("when")} value={frequency} onChange={(event) => setFrequency(event.target.value)} options={FREQUENCIES.map((value) => ({ value, label: t(`frequency.${value}`) }))} />
        {frequency === "weekly" ? (
          <SelectField name="weekly_day" label={t("day")} value={day} onChange={event => setDay(event.target.value)} options={WEEK.map((value) => ({ value, label: t(`week.${value}`) }))} />
        ) : null}
        {frequency === "instant" ? null : <TextField name="daily_hour" label={t("hour")} hint={t("tehran")} value={hour} onChange={event => setHour(event.target.value)} required maxLength={5} inputMode="numeric" />}
        <fieldset className="grid gap-2">
          <legend className="mb-2 text-sm font-medium">{t("where")}</legend>
          {(["in_app", "email"] as const).map((value) => (
            <label key={value} className="flex items-center gap-3 text-sm">
              <input type="checkbox" name="channels" value={value} checked={channels.includes(value)}
                onChange={e => setChannels(e.target.checked ? [...channels, value] : channels.filter(c => c !== value))}
                className="size-4 accent-fg" />
              {t(`channel.${value}`)}
            </label>
          ))}
        </fieldset>
        <p className="text-sm text-muted">{t(channels.length ? "pauseOne" : "pickChannel")}{" "}
          <AppLink href="/account" target="_blank" rel="noopener noreferrer" className="underline underline-offset-4">{t("quietSettings")}</AppLink>
        </p>
        <SubmitButton disabled={!channels.length}>
          <Bell aria-hidden /> {initial.id ? t("save") : t("create")}
        </SubmitButton>
      </div>
    </ActionForm>
  );
}
