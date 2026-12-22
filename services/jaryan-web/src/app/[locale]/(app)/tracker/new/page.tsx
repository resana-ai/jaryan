import { getTranslations } from "next-intl/server";
import { Fresh } from "@/components/action-form";
import { Head } from "@/components/intro";
import { ImportCards } from "@/components/import-cards";
import { NewCard } from "@/components/new-card";
import { param } from "@/components/pager";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/server";
import { laneName } from "@/lib/pipeline";
import { webUrl } from "@/lib/jobs";
import { pageLocale, type PageProps } from "@/lib/page";

export async function generateMetadata({ params }: PageProps) {
  const { locale } = await params;
  return { title: (await getTranslations({ locale, namespace: "tracker" }))("newTitle") };
}

/** By hand, or filled in by the browser extension from the page the person was looking at. Nothing is stored before they press the button. */
export default async function NewCardPage({ params, searchParams }: PageProps) {
  await pageLocale(params);
  const t = await getTranslations("tracker");
  const sp = await searchParams;
  const board = unwrap(await (await api()).GET("/v1/me/pipeline"));
  const origin = param(sp, "origin") === "extension" ? "extension" : "manual";
  return (
    <div className="mx-auto max-w-2xl">
      <Head back={{ label: t("title"), href: "/tracker" }} title={t("newTitle")} description={origin === "extension" ? t("fromExtension") : t("newBody")} />
      <Fresh>
        <NewCard
          draft={{ title: param(sp, "title")?.slice(0, 500), company: param(sp, "company")?.slice(0, 255), url: webUrl(param(sp, "url"))?.slice(0, 2000), origin }}
          lanes={board.lanes.map((lane) => ({ value: lane.key, label: laneName(lane, t) }))}
        />
        {origin === "manual" && !param(sp, "title") ? (
          <div className="mt-5">
            <ImportCards />
          </div>
        ) : null}
      </Fresh>
    </div>
  );
}
