"use client";

import { Input } from "@resana/ui/input";
import { NativeSelect } from "@resana/ui/select";
import { X } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { type KeyboardEvent, type ReactNode, useState } from "react";
import { formatter } from "@/lib/format";
import { EMPLOYMENT, QUERY_LIST_LIMIT, REMOTE, rials, SENIORITY, SKILL_LIMIT, WITHIN } from "@/lib/jobs";

export interface Suggestion {
  value: string;
  count: number;
}

const chip =
  "relative inline-flex min-h-9 cursor-pointer items-center gap-1.5 rounded-control border border-line-strong px-3 text-sm hover:bg-surface-2 has-checked:border-fg has-checked:bg-fg has-checked:text-bg has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-ring";

function Group({ legend, children }: { legend: string; children: ReactNode }) {
  return (
    <fieldset className="min-w-0">
      <legend className="mb-2 text-sm font-medium">{legend}</legend>
      <div className="flex flex-wrap gap-2">{children}</div>
    </fieldset>
  );
}

/** Words typed one at a time: Enter adds one, its button takes it away. */
function Words({ label, hint, values, options = [], limit, onChange }: { label: string; hint: string; values: string[]; options?: Suggestion[]; limit: number; onChange: (values: string[]) => void }) {
  const t = useTranslations("filters");
  const f = formatter(useLocale());
  const [typed, setTyped] = useState("");
  const add = (raw: string) => {
    const value = raw.trim();
    if (value && !values.includes(value) && values.length < limit) onChange([...values, value]);
    setTyped("");
  };
  const key = (event: KeyboardEvent) => {
    if (event.key !== "Enter" || event.nativeEvent.isComposing) return;
    event.preventDefault(); // the word, not the form around it
    add(typed);
  };
  const others = values.length >= limit ? [] : options.filter((option) => !values.includes(option.value)).slice(0, 5);
  return (
    <div className="grid min-w-0 gap-2">
      <label className="grid gap-2 text-sm font-medium">
        {label}
        <Input value={typed} disabled={values.length >= limit} placeholder={hint} maxLength={60} autoComplete="off" onChange={(event) => setTyped(event.target.value)} onKeyDown={key} onBlur={() => add(typed)} />
      </label>
      {values.length || others.length ? (
        <div className="flex flex-wrap gap-2">
          {values.map((value) => (
            <button
              key={value}
              type="button"
              aria-label={t("remove", { value })}
              onClick={() => onChange(values.filter((v) => v !== value))}
              className="inline-flex min-h-9 max-w-full items-center gap-1.5 rounded-control bg-fg px-3 text-sm text-bg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            >
              <bdi className="truncate">{value}</bdi>
              <X aria-hidden className="size-3.5 shrink-0" />
            </button>
          ))}
          {others.map((option) => (
            <button
              key={option.value}
              type="button"
              onClick={() => onChange([...values, option.value])}
              className="inline-flex min-h-9 max-w-full items-center gap-1.5 rounded-control border border-line-strong px-3 text-sm hover:bg-surface-2 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            >
              <bdi className="truncate">{option.value}</bdi>
              <span className="text-muted">{f.number(option.count)}</span>
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}

/** Follow a removed filter or a different saved search, keeping edits through unrelated address changes. */
function useFilterText(source: string) {
  const [draft, setDraft] = useState({ source, value: source });
  if (source !== draft.source) setDraft({ source, value: source });
  return [draft.value, (value: string) => setDraft({ source, value })] as const;
}

/** What narrows a search, bound to an address: the search page and the alert form use the same fields. */
export function FilterFields({ address, cities, onChange }: { address: URLSearchParams; cities?: Suggestion[]; onChange: (next: URLSearchParams) => void }) {
  const t = useTranslations("filters");
  const labels = useTranslations("job");
  const errors = useTranslations("errors");
  const [pay, setPay] = useFilterText(address.get("pay") ?? "");
  const [company, setCompany] = useFilterText(address.get("company") ?? "");
  const payError = pay.trim() && rials(pay) === undefined ? errors("invalidField") + ". " + t("payHint") : "";
  const change = (name: string, values: string[]) => {
    const next = new URLSearchParams(address);
    next.delete(name);
    next.delete("page");
    for (const value of values) if (value) next.append(name, value);
    onChange(next);
  };
  const choices = (name: string, legend: string, values: readonly string[]) => {
    const chosen = address.getAll(name);
    return (
      <Group legend={legend}>
        {values.map((value) => (
          <label key={value} className={chip}>
            <input
              type="checkbox"
              checked={chosen.includes(value)}
              onChange={(event) => change(name, event.target.checked ? [...chosen, value] : chosen.filter((v) => v !== value))}
              className="absolute inset-0 cursor-pointer opacity-0"
            />
            {labels(`${name}.${value}`)}
          </label>
        ))}
      </Group>
    );
  };
  return (
    <div className="grid gap-5">
      <label className="grid gap-2 text-sm font-medium">
        {t("within")}
        <NativeSelect value={address.get("within") ?? ""} onChange={(event) => change("within", [event.target.value])}>
          <option value="">{t("anyTime")}</option>
          {WITHIN.map((value) => (
            <option key={value} value={value}>
              {t(`withinValues.${value}`)}
            </option>
          ))}
        </NativeSelect>
      </label>
      <Words label={t("city")} hint={t("cityHint")} limit={QUERY_LIST_LIMIT} values={address.getAll("city")} options={cities} onChange={(values) => change("city", values)} />
      {choices("remote", t("remote"), REMOTE)}
      {choices("type", t("type"), EMPLOYMENT)}
      {choices("level", t("level"), SENIORITY)}
      <Words label={t("skill")} hint={t("skillHint")} limit={SKILL_LIMIT} values={address.getAll("skill")} onChange={(values) => change("skill", values)} />
      <label className="grid gap-2 text-sm font-medium">
        {t("pay")}
        <Input
          inputMode="decimal"
          value={pay}
          placeholder={t("payHint")}
          ref={(field) => field?.setCustomValidity(payError)}
          aria-invalid={Boolean(payError)}
          onChange={(event) => setPay(event.target.value)}
          onBlur={() => { if (!payError) change("pay", [pay.trim()]); }}
          onKeyDown={(event) => {
            if (event.key !== "Enter" || event.nativeEvent.isComposing) return;
            event.preventDefault();
            if (event.currentTarget.reportValidity()) change("pay", [pay.trim()]);
          }}
        />
        {payError ? <span role="alert" className="text-xs text-danger">{payError}</span> : <span className="text-xs font-normal text-muted">{t("payNote")}</span>}
      </label>
      <label className="grid gap-2 text-sm font-medium">
        {t("company")}
        <Input
          value={company}
          maxLength={100}
          onChange={(event) => setCompany(event.target.value)}
          onBlur={() => change("company", [company.trim()])}
          onKeyDown={(event) => {
            if (event.key !== "Enter") return;
            event.preventDefault();
            change("company", [company.trim()]);
          }}
        />
      </label>
    </div>
  );
}
