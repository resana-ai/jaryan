"use client";

import { Paperclip } from "lucide-react";
import { Field } from "@resana/ui/field";
import { Input } from "@resana/ui/input";
import { useTranslations } from "next-intl";
import { useState } from "react";
import type { FormAction } from "@/lib/action-result";
import { ActionForm, SubmitButton } from "./action-form";

export const MAX_FILE = 10 * 1024 * 1024;

/** One file for a card. A file that is too large is stopped here, before it is sent. */
export function FileForm({ card, action }: { card: string; action: FormAction }) {
  const t = useTranslations("files");
  const [large, setLarge] = useState(false);
  return (
    <ActionForm action={action} success={t("added")} className="grid gap-3">
      <input type="hidden" name="id" value={card} />
      <Field label={t("choose")} hint={t("hint")} error={large ? t("large") : undefined}>
        <Input name="file" type="file" required accept=".pdf,.docx,.png,.jpg,.jpeg,.txt" onChange={(event) => setLarge((event.target.files?.[0]?.size ?? 0) > MAX_FILE)} className="h-auto py-2" />
      </Field>
      <SubmitButton variant="outline" disabled={large} className="justify-self-start">
        <Paperclip aria-hidden /> {t("add")}
      </SubmitButton>
    </ActionForm>
  );
}
