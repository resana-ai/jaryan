"use client";

import { Alert } from "@resana/ui/alert";
import { Button } from "@resana/ui/button";
import { ClipboardList, Plus, ScanText } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useRef, useState } from "react";
import type { components } from "@/lib/api/sources";
import { createCard, readPosting } from "@/lib/mutations";
import { ActionForm, SubmitButton } from "./action-form";
import { Care } from "./care";
import { AreaField, SelectField, TextField } from "./form-field";
import { usePay } from "./job-card";
import { Section } from "./parts";

type Read = components["schemas"]["PostingRead"];
export type CardDraft = { title?: string; company?: string; url?: string; origin: "manual" | "extension" };

/** Any posting becomes a card: read from its text or address, checked by the person, and only then stored. */
export function NewCard({ draft, lanes }: { draft: CardDraft; lanes: { value: string; label: string }[] }) {
  const t = useTranslations("tracker");
  const [read, setRead] = useState<Read | null>(null);
  const [proposal, setProposal] = useState<Read | null>(null);
  const [lane, setLane] = useState(lanes[0]?.value);
  const [round, setRound] = useState(0);
  const edited = useRef(false);
  const source = useRef(0);
  const title = useRef<HTMLInputElement>(null);
  const notes = useDetails(read);
  const markEdited = () => { edited.current = true; };
  const sourceChanged = () => {
    source.current += 1;
    setProposal(null);
  };
  const fill = (posting: Read) => {
    edited.current = false;
    setProposal(null);
    setRead(posting);
    setRound((current) => current + 1);
  };
  const interpret = async (form: FormData) => {
    source.current += 1;
    const revision = source.current;
    setProposal(null);
    const result = await readPosting(form);
    if (source.current === revision && result.ok && result.data) {
      if (edited.current) setProposal(result.data);
      else fill(result.data);
    }
    return result;
  };
  useEffect(() => () => { source.current += 1; }, []);
  return (
    <div className="grid gap-5">
      {draft.origin === "extension" ? null : (
        <Section Icon={ScanText} title={t("read")} description={t("readBody")}>
          <ActionForm action={interpret} keep className="grid gap-4">
            <TextField name="url" label={t("link")} type="url" dir="ltr" maxLength={2000} placeholder="https://" hint={t("readLinkHint")} onChange={sourceChanged} />
            <AreaField name="text" label={t("readText")} rows={5} maxLength={20_000} hint={t("readTextHint")} onChange={sourceChanged} />
            <SubmitButton variant="outline" className="justify-self-start">
              <ScanText aria-hidden /> {t("readGo")}
            </SubmitButton>
          </ActionForm>
        </Section>
      )}
      <Section Icon={ClipboardList} title={t("opening")}>
        {proposal ? (
          <Alert title={t("editedCard")} tone="warning">
            <p className="[overflow-wrap:anywhere]">{t("reviewEdits", { title: proposal.title })}</p>
            <div className="mt-3 flex flex-wrap gap-2">
              <Button type="button" variant="outline" onClick={() => { setProposal(null); title.current?.focus(); }}>
                {t("keepEdits")}
              </Button>
              <Button type="button" onClick={() => {
                fill(proposal);
                requestAnimationFrame(() => {
                  if (document.activeElement === document.body) title.current?.focus();
                });
              }}>
                {t("replaceEdits")}
              </Button>
            </div>
          </Alert>
        ) : null}
        {read ? <Alert title={t("readDone")}>{read.only_title ? t("readOnlyTitleFound") : t("readCheck")}</Alert> : null}
        {read?.warnings.length ? <Care warnings={read.warnings} /> : null}
        <ActionForm key={round} action={createCard} success={t("added")} className="grid gap-4">
          <input type="hidden" name="origin" value={draft.origin} />
          <TextField name="title" ref={title} label={t("jobTitle")} required maxLength={500} defaultValue={read?.title ?? draft.title} onChange={markEdited} />
          <TextField name="company_name" label={t("company")} maxLength={255} defaultValue={read ? read.company ?? "" : draft.company} onChange={markEdited} />
          <TextField name="external_url" label={t("link")} type="url" dir="ltr" maxLength={2000} placeholder="https://" defaultValue={read ? read.url ?? "" : draft.url} onChange={markEdited} />
          <SelectField name="lane" label={t("stageLabel")} options={lanes} value={lane} onChange={(event) => setLane(event.target.value)} />
          <AreaField name="notes" label={t("notes")} rows={4} maxLength={5000} defaultValue={notes} onChange={markEdited} />
          <SubmitButton className="justify-self-start">
            <Plus aria-hidden /> {t("add")}
          </SubmitButton>
        </ActionForm>
      </Section>
    </div>
  );
}

/** What a card has no field for goes to its notes, where the person can change it. */
function useDetails(read: Read | null): string | undefined {
  const t = useTranslations("job");
  const locale = useLocale();
  const pay = usePay();
  if (!read) return undefined;
  const money = pay(read);
  const lines = [
    read.city ? `${t("place")}: ${read.city}` : null,
    read.remote_mode ? `${t("mode")}: ${t(`remote.${read.remote_mode as "remote"}`)}` : null,
    read.employment_type ? `${t("employment")}: ${t(`type.${read.employment_type as "full_time"}`)}` : null,
    read.seniority_level ? `${t("seniority")}: ${t(`level.${read.seniority_level as "junior"}`)}` : null,
    money ? `${t("pay")}: ${money}` : null,
    read.skills.length ? `${t("skills")}: ${read.skills.join(locale === "en" ? ", " : "، ")}` : null,
  ];
  return lines.filter(Boolean).join("\n") || undefined;
}
