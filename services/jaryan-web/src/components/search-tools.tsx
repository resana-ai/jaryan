import { Button } from "@resana/ui/button";
import { Bookmark, Save, Trash2, X } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/server";
import { formatter } from "@/lib/format";
import { addressOf, FILTER_KEYS } from "@/lib/jobs";
import { forgetSearch, keepSearch } from "@/lib/mutations";
import { ActionButton, ActionForm, SubmitButton } from "./action-form";
import { AppLink } from "./app-link";
import { TextField } from "./form-field";

/** What narrows the list now, each part removable. Plain links, so they work before any script has loaded. */
export async function ActiveFilters({ address }: { address: string }) {
  const t = await getTranslations("filters");
  const job = await getTranslations("job");
  const f = formatter(await getLocale());
  const params = new URLSearchParams(address);
  const chosen = FILTER_KEYS.flatMap((key) => params.getAll(key).map((value) => ({ key, value })));
  if (!chosen.length) return null;
  const label = ({ key, value }: (typeof chosen)[number]) =>
    key === "remote" || key === "type" || key === "level"
      ? job(`${key}.${value}` as "remote.remote")
      : key === "within"
        ? t(`withinValues.${value as "7d"}`)
        : key === "pay"
          ? t("payFrom", { value: f.number(Number(value)) })
          : value;
  const without = (gone: (typeof chosen)[number]) => {
    const next = new URLSearchParams([...params].filter(([key, value]) => !(key === gone.key && value === gone.value)));
    return `/jobs${next.size ? `?${next}` : ""}`;
  };
  return (
    <ul aria-label={t("active")} className="mb-4 flex flex-wrap gap-2">
      {chosen.map((item) => (
        <li key={`${item.key}:${item.value}`}>
          <AppLink
            href={without(item)}
            scroll={false}
            aria-label={t("remove", { value: label(item) })}
            className="inline-flex min-h-9 items-center gap-1.5 rounded-control border border-line-strong bg-surface px-3 text-sm hover:bg-surface-2"
          >
            <bdi>{label(item)}</bdi>
            <X aria-hidden className="size-4 text-muted" />
          </AppLink>
        </li>
      ))}
    </ul>
  );
}

/** Searches the person keeps: one click opens one. The search on the page can be added under a name. */
export async function SavedSearches({ address }: { address: string }) {
  const t = await getTranslations("jobs");
  const kept = unwrap(await (await api()).GET("/v1/me/searches"));
  const all = kept.map((item) => ({ ...item, address: addressOf(item.query, item.filters) }));
  const here = all.find((item) => item.address === address);
  if (!all.length && !address) return null;
  return (
    <div className="mb-4 flex flex-wrap items-center gap-2">
      {all.length ? (
        <ul aria-label={t("kept")} className="contents">
          {all.map((item) => (
            <li key={item.id}>
              <Button asChild size="sm" variant={item === here ? "primary" : "outline"}>
                <AppLink href={`/jobs${item.address ? `?${item.address}` : ""}`} aria-current={item === here ? "true" : undefined}>
                  <Bookmark aria-hidden /> <bdi>{item.name}</bdi>
                </AppLink>
              </Button>
            </li>
          ))}
        </ul>
      ) : null}
      {here ? (
        <ActionButton
          action={forgetSearch}
          fields={{ id: here.id }}
          success={t("forgotten")}
          variant="ghost"
          size="sm"
          confirm={{ title: t("forgetTitle"), description: here.name, label: t("forget"), tone: "danger" }}
        >
          <Trash2 aria-hidden /> {t("forget")}
        </ActionButton>
      ) : address ? (
        <details className="group">
          <summary className="inline-flex min-h-9 cursor-pointer list-none items-center gap-2 rounded-control px-3 text-sm font-medium hover:bg-surface-2 [&::-webkit-details-marker]:hidden">
            <Bookmark aria-hidden className="size-4" /> {t("keep")}
          </summary>
          <ActionForm key={all.length} action={keepSearch} success={t("keptDone")} className="mt-2 flex flex-wrap items-end gap-3">
            <input type="hidden" name="address" value={address} />
            <TextField name="name" label={t("keepName")} required maxLength={80} className="min-w-56" />
            <SubmitButton variant="outline">
              <Save aria-hidden /> {t("keepSave")}
            </SubmitButton>
          </ActionForm>
        </details>
      ) : null}
    </div>
  );
}
