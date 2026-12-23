"use client";

import { Alert } from "@resana/ui/alert";
import { Button } from "@resana/ui/button";
import { Field } from "@resana/ui/field";
import { Input } from "@resana/ui/input";
import { Download, Upload } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import type { components } from "@/lib/api/schema";
import { formatter } from "@/lib/format";
import { importCards } from "@/lib/mutations";
import { ActionForm, SubmitButton } from "./action-form";
import { Section } from "./parts";

type Result = components["schemas"]["Imported"];

/** A board kept in a spreadsheet comes in as cards; rows that cannot be read are named, the others are added. */
export function ImportCards() {
  const t = useTranslations("csv");
  const f = formatter(useLocale());
  const [done, setDone] = useState<Result | null>(null);
  return (
    <Section
      title={t("title")}
      description={t("body")}
      actions={
        <Button asChild variant="ghost" size="sm">
          <a href="/api/export/board" download="jaryan-board.csv">
            <Download aria-hidden /> {t("export")}
          </a>
        </Button>
      }
    >
      <ActionForm action={importCards} reset onSuccess={(result) => setDone(result.data ?? null)} className="grid gap-3">
        <Field label={t("file")} hint={t("hint")}>
          <Input name="csv" type="file" required accept=".csv,text/csv" className="h-auto py-2" />
        </Field>
        <SubmitButton variant="outline" className="justify-self-start">
          <Upload aria-hidden /> {t("go")}
        </SubmitButton>
      </ActionForm>
      <div role="status">
        {done ? (
          <Alert tone={done.skipped.length ? "warning" : "success"} title={t("added", { count: done.added })}>
            {done.skipped.length ? (
              <ul className="grid gap-1">
                {done.skipped.slice(0, 20).map((row) => (
                  <li key={row.row}>{t("skipped", { row: f.number(row.row), reason: t(`reason.${row.reason as "full"}`) })}</li>
                ))}
              </ul>
            ) : null}
          </Alert>
        ) : null}
      </div>
    </Section>
  );
}
