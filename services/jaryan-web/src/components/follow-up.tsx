"use client";

import { Button } from "@resana/ui/button";
import { Field } from "@resana/ui/field";
import { Textarea } from "@resana/ui/input";
import { RefineText } from "@resana/ui/refine";
import { toast } from "@resana/ui/toast";
import { Copy, Mail } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";

const FOLLOW_UP_LIMIT = 3000;

/**
 * A message to the employer, written and sent by the person: Jaryan opens their own mail app or copies the text.
 * It starts from the facts of the card; the refiner may only use those facts.
 */
export function FollowUp({ title, company, contact, email, applied }: { title: string; company: string | null; contact: string | null; email: string | null; applied: string | null }) {
  const t = useTranslations("followUp");
  const locale = useLocale() === "en" ? "en" : "fa";
  const template = [
    contact ? t("dear", { name: contact }) : t("hello"),
    applied ? t("firstApplied", { title, date: applied }) : t("first", { title }),
    t("ask"),
  ].join("\n\n");
  // The card can refresh while this separate, unsent message is being edited.
  // Keep its original context until the person accepts a change of recipient or facts.
  const context = JSON.stringify([locale, title, company, contact, email, applied]);
  const [draft, setDraft] = useState<{ text: string; context: string } | null>(null);
  const text = draft?.text ?? template;
  const changed = draft !== null && draft.context !== context;
  const edit = (value: string) => setDraft(value === template && !changed ? null : { text: value, context: draft?.context ?? context });
  const facts = Object.fromEntries(Object.entries({ job_title: title, company, contact_name: contact, applied_on: applied }).filter(([, value]) => value));
  return (
    <div className="grid gap-3">
      <Field label={t("text")}>
        <Textarea rows={7} maxLength={FOLLOW_UP_LIMIT} value={text} onChange={(event) => edit(event.target.value)} />
      </Field>
      {changed ? (
        <div className="grid gap-2 rounded-control border border-line p-3">
          <p role="alert" className="grid gap-1 text-sm">
            {t("detailsChanged")}
            <bdi className="wrap-anywhere">{[title, company, contact, email, applied].filter(Boolean).join(" · ")}</bdi>
          </p>
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="outline" onClick={() => setDraft({ text, context })}>{t("keepDraft")}</Button>
            <Button type="button" variant="outline" onClick={() => setDraft(null)}>{t("newDraft")}</Button>
          </div>
        </div>
      ) : (
        <RefineText key={context} product="jaryan" surface="follow_up" maxLength={FOLLOW_UP_LIMIT} locale={locale} field={t("text")} facts={facts} actions={["clearer", "shorten", "formal", "friendly", "fix"]} read={() => text} write={edit} />
      )}
      <div className="flex flex-wrap gap-2">
        <Button
          variant="outline"
          onClick={() =>
            navigator.clipboard.writeText(text).then(
              () => toast({ title: t("copied"), tone: "success" }),
              () => toast({ title: t("notCopied"), tone: "danger" }),
            )
          }
        >
          <Copy aria-hidden /> {t("copy")}
        </Button>
        {email && !changed ? (
          <Button asChild variant="outline">
            <a href={`mailto:${encodeURIComponent(email)}?subject=${encodeURIComponent(title)}&body=${encodeURIComponent(text)}`}>
              <Mail aria-hidden /> {t("mail")}
            </a>
          </Button>
        ) : null}
      </div>
    </div>
  );
}
