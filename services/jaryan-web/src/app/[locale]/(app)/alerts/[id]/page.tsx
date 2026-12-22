import { getTranslations } from "next-intl/server";
import { Fresh } from "@/components/action-form";
import { AlertForm } from "@/components/alert-form";
import { Head } from "@/components/intro";
import { cities, valuesOf } from "@/lib/alerts";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/server";
import { pageLocale, recordId, type RecordProps } from "@/lib/page";

export async function generateMetadata({ params }: RecordProps) {
  const { locale } = await params;
  return { title: (await getTranslations({ locale, namespace: "alerts" }))("editTitle") };
}

export default async function AlertPage({ params }: RecordProps) {
  await pageLocale(params);
  const id = await recordId(params);
  const t = await getTranslations("alerts");
  const alert = unwrap(await (await api()).GET("/v1/alerts/{alert_id}", { params: { path: { alert_id: id } } }));
  return (
    <>
      <Head back={{ label: t("title"), href: "/alerts" }} title={<bdi>{alert.name}</bdi>} description={t("editBody")} />
      <Fresh>
        <AlertForm initial={valuesOf(alert)} cities={await cities()} />
      </Fresh>
    </>
  );
}
