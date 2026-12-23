"use client";

import { Link2, RefreshCw, Trash2 } from "lucide-react";
import { CopyButton } from "@resana/ui/copy-button";
import { Field } from "@resana/ui/field";
import { Input } from "@resana/ui/input";
import { unstable_rethrow } from "next/navigation";
import { useTranslations } from "next-intl";
import { useRef, useState } from "react";
import type { ActionResult } from "@/lib/action-result";
import type { components } from "@/lib/api/schema";
import { endFeed, newFeed } from "@/lib/mutations";
import { ActionButton } from "./action-form";

/** A secret address for a calendar app. It is shown once; afterwards it can only be replaced or switched off. */
export function CalendarFeed({ on, since }: { on: boolean; since: string | null }) {
  const t = useTranslations("feed");
  const [changing, setChanging] = useState(false);
  const [url, setUrl] = useState<string | null>(null);
  const [unknown, setUnknown] = useState(false);
  const active = useRef(false);
  const unconfirmed = (status: number) => {
    // The API may have committed the change even though its response was lost.
    setUrl(null);
    setUnknown(true);
    return { ok: false as const, error: { title: t("calendarUnknown"), status } };
  };
  // Do not restore an old response over a later revocation, even across two quick clicks.
  const exclusive = <T,>(run: () => Promise<ActionResult<T>>) => async (): Promise<ActionResult<T>> => {
    if (active.current) return { ok: false, error: { title: t("calendarPending"), status: 409 } };
    active.current = true;
    setChanging(true);
    try {
      const result = await run();
      if (result.ok) setUnknown(false);
      else if (result.error.status >= 500) return unconfirmed(result.error.status);
      return result;
    } catch (error) {
      unstable_rethrow(error);
      return unconfirmed(504);
    } finally {
      active.current = false;
      setChanging(false);
    }
  };
  const keep = (result: { data?: components["schemas"]["Feed"] }) => setUrl(result.data?.url ?? null);
  return (
    <div className="grid gap-3">
      {unknown ? <p role="alert" className="text-sm leading-6">{t("calendarUnknown")}</p> : url && on ? (
        <div className="grid gap-2">
          <Field label={t("address")} hint={t("once")}>
            <Input readOnly dir="ltr" value={url} onFocus={(event) => event.target.select()} />
          </Field>
          <CopyButton text={url} key={url} disabled={changing} size="sm" className="min-h-[44px] justify-self-start" />
        </div>
      ) : on ? (
        <p className="text-sm text-muted">{t("on", { date: since ?? "" })}</p>
      ) : null}
      <div className="flex flex-wrap gap-2">
        {on ? (
          <>
            <ActionButton action={exclusive(newFeed)} disabled={changing} className="min-h-[44px]" onSuccess={keep} success={t("renewed")} variant="outline" size="sm" confirm={{ title: t("renewTitle"), description: t("renewBody"), label: t("renew") }}>
              <RefreshCw aria-hidden /> {t("renew")}
            </ActionButton>
            <ActionButton action={exclusive(endFeed)} onSuccess={() => setUrl(null)} disabled={changing} className="min-h-[44px]" success={t("ended")} variant="ghost" size="sm" confirm={{ title: t("endTitle"), description: t("endBody"), label: t("end"), tone: "danger" }}>
              <Trash2 aria-hidden /> {t("end")}
            </ActionButton>
          </>
        ) : (
          <ActionButton action={exclusive(newFeed)} disabled={changing} className="min-h-[44px]" onSuccess={keep} success={t("made")} variant="outline" size="sm">
            <Link2 aria-hidden /> {t("make")}
          </ActionButton>
        )}
      </div>
    </div>
  );
}
