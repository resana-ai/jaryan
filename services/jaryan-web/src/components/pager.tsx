import { Button } from "@resana/ui/button";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { formatter } from "@/lib/format";
import type { Search } from "@/lib/page";
import { AppLink } from "./app-link";

/** Numbered pages as plain links that keep the current filters: `?page=2`. */
export async function Pager({ path, params, page, pages }: { path: string; params: Search; page: number; pages: number }) {
  if (pages < 2) return null;
  const t = await getTranslations("common");
  const f = formatter(await getLocale());
  const link = (to: number) => {
    const query = new URLSearchParams();
    for (const [key, value] of Object.entries(params)) for (const v of [value ?? []].flat()) if (key !== "page") query.append(key, v);
    if (to > 1) query.set("page", String(to));
    return `${path}${query.size ? `?${query}` : ""}`;
  };
  return (
    <nav aria-label={t("pages")} className="flex items-center justify-between gap-3 py-4">
      {page > 1 ? (
        <Button asChild variant="outline" size="sm">
          <AppLink href={link(page - 1)} rel="prev">
            <ChevronRight aria-hidden className="ltr:rotate-180" />
            {t("previousPage")}
          </AppLink>
        </Button>
      ) : (
        <span />
      )}
      <p className="text-sm text-muted">{t("pageOf", { page: f.number(page), pages: f.number(pages) })}</p>
      {page < pages ? (
        <Button asChild variant="outline" size="sm">
          <AppLink href={link(page + 1)} rel="next">
            {t("nextPage")}
            <ChevronLeft aria-hidden className="ltr:rotate-180" />
          </AppLink>
        </Button>
      ) : (
        <span />
      )}
    </nav>
  );
}

/** First value of a search param. */
export function param(params: Search, key: string): string | undefined {
  return [params[key] ?? []].flat()[0] || undefined;
}
