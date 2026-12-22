import { getTranslations } from "next-intl/server";
import { Fresh } from "@/components/action-form";
import { AlertForm } from "@/components/alert-form";
import { Head } from "@/components/intro";
import { cities, initialAlert } from "@/lib/alerts";
import { pageLocale, type PageProps } from "@/lib/page";

export async function generateMetadata({ params }: PageProps) {
  const { locale } = await params;
  return { title: (await getTranslations({ locale, namespace: "alerts" }))("newTitle") };
}

export default async function NewAlertPage({ params, searchParams }: PageProps) {
  await pageLocale(params);
  const t = await getTranslations("alerts");
  const terms = await searchParams;
  const initial = await initialAlert(terms);
  return (
    <>
      <Head back={{ label: t("title"), href: "/alerts" }} title={t("newTitle")} description={t("newBody")} />
      <Fresh key={typeof terms.saved === "string" ? terms.saved : "new"}>
        <AlertForm initial={initial} cities={await cities()} />
      </Fresh>
    </>
  );
}
