import { Button } from "@resana/ui/button";
import { ArrowLeft, Lightbulb, X } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { reviewAlertLink } from "@/lib/alerts";
import { api } from "@/lib/api/client";
import { formatter } from "@/lib/format";
import { hideAdvice } from "@/lib/mutations";
import { ActionButton } from "./action-form";
import { AppLink } from "./app-link";

/** Next steps by rule, each with its reason and date. Without the API's answer the page simply goes without them. */
export async function NextSteps({ card }: { card?: string }) {
  const { data } = await (await api()).GET("/v1/me/advice", { params: { query: { card_id: card } } });
  if (!data?.length) return null;
  const t = await getTranslations("advice");
  const f = formatter(await getLocale());
  const link = (item: (typeof data)[number]) =>
    item.kind === "search_alert" ? reviewAlertLink(item.key) : item.job_id ? `/jobs/${item.job_id}` : `/tracker/${item.card_id}${item.kind === "no_answer" ? "?write=follow-up#follow-up" : item.kind === "interview_soon" || item.kind === "offer_answer" ? "#help" : ""}`;
  return (
    <section aria-label={t("title")} className="mb-5 rounded-card border border-line bg-surface">
      <h2 className="flex items-center gap-2 px-5 pt-4 font-semibold">
        <Lightbulb aria-hidden className="size-5" /> {t("title")}
      </h2>
      <ul className="divide-y divide-line px-5 pb-2">
        {data.map((item) => (
          <li key={item.key} className="flex flex-wrap items-center gap-3 py-3">
            <div className="min-w-0 flex-1 basis-64 text-sm">
              <p className="font-medium">{t(`step.${item.kind}`, { title: item.title })}</p>
              <p className="text-muted">{t(`why.${item.kind}`, { date: item.at ? (item.kind === "no_answer" || item.kind === "saved_waits" ? f.date(item.at) : f.dateTime(item.at)) : "" })}</p>
            </div>
            <Button asChild variant="outline" size="sm">
              <AppLink href={link(item)}><ArrowLeft aria-hidden className="ltr:rotate-180" /> {t(`go.${item.kind}`)}</AppLink>
            </Button>
            <ActionButton action={hideAdvice} fields={{ key: item.key }} success={t("hidden")} variant="ghost" size="sm" aria-label={`${t("hide")}: ${item.title}`}>
              <X aria-hidden /> {t("hide")}
            </ActionButton>
          </li>
        ))}
      </ul>
    </section>
  );
}
