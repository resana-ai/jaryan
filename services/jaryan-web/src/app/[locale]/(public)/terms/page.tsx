import { PageHeader } from "@resana/ui/page-header";
import { getTranslations } from "next-intl/server";
import { Section } from "@/components/parts";
import { pageLocale, type PageProps, titled } from "@/lib/page";

export const generateMetadata = titled("terms");
const PARTS = ["postings", "care", "owners", "reports"] as const;

export default async function Page({ params }: PageProps) {
  await pageLocale(params);
  const t = await getTranslations("terms");
  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title={t("title")} description={t("description")} />
      <div className="grid gap-5">
        {PARTS.map((part) => (
          <Section key={part} title={t(`${part}.title`)}>
            <p className="text-sm leading-7 text-muted">{t(`${part}.body`)}</p>
          </Section>
        ))}
      </div>
    </div>
  );
}
