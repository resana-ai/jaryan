"use client";

import { CopyButton } from "@resana/ui/copy-button";
import { Check, KeyRound } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { claimSource, verifyClaim } from "@/lib/mutations";
import { ActionForm, SubmitButton } from "./action-form";
import { SelectField, TextField } from "./form-field";

const MAILBOXES = ["admin", "administrator", "webmaster", "hostmaster", "postmaster"];

/** Ways to prove that a source is yours; only the ones that fit this source are offered. */
export function ClaimForm({ id, domain, methods, again }: { id: string; domain: string | null; methods: string[]; again: boolean }) {
  const t = useTranslations("sources");
  const [method, setMethod] = useState(methods[0]!);
  return (
    <ActionForm action={claimSource} success={t("started")} className={again ? "grid gap-4 border-t border-line pt-4" : "grid gap-4"}>
      <input type="hidden" name="id" value={id} />
      {again ? <p className="text-sm font-medium">{t("another")}</p> : null}
      <fieldset className="grid gap-2">
        <legend className={again ? "sr-only" : "mb-2 text-sm font-medium"}>{t("method")}</legend>
        {methods.map((value) => (
          <label key={value} className="flex cursor-pointer items-start gap-3 rounded-control border border-line p-3 has-checked:border-fg">
            <input type="radio" name="claim_method" value={value} checked={method === value} onChange={() => setMethod(value)} className="mt-1 size-4 accent-fg" />
            <span>
              <span className="block text-sm font-medium">{t(`methods.${value}`)}</span>
              <span className="text-sm text-muted">{t(`methodHelp.${value}`)}</span>
            </span>
          </label>
        ))}
      </fieldset>
      {method === "email_domain" ? (
        <SelectField name="mailbox" label={t("mailbox")} options={MAILBOXES.map((box) => ({ value: box, label: `${box}@${domain}` }))} dir="ltr" />
      ) : null}
      <SubmitButton variant={again ? "outline" : undefined} className="justify-self-start">
        <KeyRound aria-hidden /> {t("start")}
      </SubmitButton>
    </ActionForm>
  );
}

/** What to publish, with a button to copy each value; the code from an email is typed here instead. */
export function ClaimSteps({ id, method, steps, until }: { id: string; method: string; steps: Record<string, string>; until: string }) {
  const t = useTranslations("sources");
  return (
    <div className="grid gap-4">
      <p className="text-sm">{t(`todo.${method}`)}</p>
      {method === "email_domain" ? (
        <ActionForm action={verifyClaim} success={t("verified")} className="flex flex-wrap items-end gap-3">
          <input type="hidden" name="id" value={id} />
          <TextField name="code" label={t("code")} required maxLength={64} dir="ltr" autoComplete="one-time-code" className="min-w-48 flex-1" />
          <SubmitButton>
            <Check aria-hidden /> {t("confirm")}
          </SubmitButton>
        </ActionForm>
      ) : (
        <dl className="grid gap-3">
          {Object.entries(steps).map(([name, value]) => (
            <div key={name} className="grid gap-1.5">
              <dt className="text-sm text-muted">{t(`steps.${name}`)}</dt>
              <dd className="flex min-w-0 items-center gap-2">
                <code dir="ltr" className="min-w-0 flex-1 break-all rounded-control bg-surface-2 px-3 py-2 text-start text-sm">
                  {value}
                </code>
                <CopyButton text={value} size="sm" />
              </dd>
            </div>
          ))}
        </dl>
      )}
      <p className="text-sm text-muted">{t("until", { time: until })}</p>
    </div>
  );
}
