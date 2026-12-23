"use client";

import { Plus } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { createSource } from "@/lib/mutations";
import { ActionForm, SubmitButton } from "./action-form";
import { SelectField, TextField } from "./form-field";

const KINDS = ["rss", "atom", "greenhouse", "telegram", "bale"] as const;

/** Registers a source. A channel needs its handle and Telegram has one way of access, so the fields follow the kind.
 * Telegram stands here only while its reader is switched on (TELEGRAM_CHANNELS). */
export function SourceForm({ telegram }: { telegram: boolean }) {
  const t = useTranslations("ops");
  const names = useTranslations("sources");
  const [kind, setKind] = useState<string>("rss");
  const channel = kind === "telegram" || kind === "bale";
  const modes = kind === "telegram" ? ["mtproto_public"] : ["partnership_feed", "official_api", "robots_crawl"];
  return (
    <ActionForm action={createSource} success={t("created")} reset className="grid gap-4">
      <div className="grid items-start gap-4 sm:grid-cols-2">
        <TextField name="name" label={t("name")} required maxLength={255} />
        <TextField name="slug" label={t("slug")} hint={t("slugHint")} required pattern="[a-z0-9][a-z0-9\-]{1,98}" dir="ltr" />
        <SelectField name="kind" label={t("kind")} value={kind} onChange={(event) => setKind(event.target.value)} options={KINDS.filter((value) => telegram || value !== "telegram").map((value) => ({ value, label: names(`kind.${value}`) }))} />
        <SelectField key={kind === "telegram" ? "t" : "o"} name="access_mode" label={t("access")} options={modes.map((value) => ({ value, label: t(`mode.${value}`) }))} />
        <TextField name="url" label={t("url")} type="url" required dir="ltr" pattern="https://.+" placeholder="https://" maxLength={1000} />
        {channel ? (
          <TextField name="channel_handle" label={t("handle")} required dir="ltr" pattern="@?[A-Za-z0-9_]{4,64}" />
        ) : (
          <TextField name="domain" label={t("domain")} hint={t("domainHint")} dir="ltr" maxLength={255} />
        )}
      </div>
      <SubmitButton className="justify-self-start">
        <Plus aria-hidden /> {t("create")}
      </SubmitButton>
    </ActionForm>
  );
}
