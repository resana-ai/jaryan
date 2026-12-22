import { Button } from "@resana/ui/button";
import { ArrowLeft, Copy, DoorOpen, KanbanSquare, Radio, TriangleAlert } from "lucide-react";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Suspense } from "react";
import { AppLink } from "@/components/app-link";
import { PublicHeader } from "@/components/frame";
import GuideArt from "@/components/guide-art";
import { ProductFigure } from "@/components/product-figure";
import { ProductGuide } from "@/components/product-guide";
import { SignInNotice } from "@/components/sign-in-notice";
import type { Search } from "@/lib/page";

/** Public landing: what Jaryan does, where its postings come from, and the ways in. */
export default async function Home({ params, searchParams }: { params: Promise<{ locale: string }>; searchParams: Promise<Search> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("home");
  const points = [
    { Icon: Radio, title: t("p1Title"), body: t("p1Body") },
    { Icon: Copy, title: t("p2Title"), body: t("p2Body") },
    { Icon: TriangleAlert, title: t("p3Title"), body: t("p3Body") },
    { Icon: DoorOpen, title: t("p4Title"), body: t("p4Body") },
  ];
  return (
    <main id="main" className="mx-auto min-h-dvh max-w-6xl px-5 pb-10">
      <PublicHeader />
      <Suspense>
        <SignInNotice searchParams={searchParams} fa={locale === "fa"} />
      </Suspense>
      <section className="product-hero">
        <div className="product-copy">
          <h1 className="tracking-display text-balance text-4xl font-bold sm:text-5xl">{t("headline")}</h1>
          <p className="max-w-prose text-pretty text-lg text-muted">{t("subtitle")}</p>
          <div className="flex flex-wrap gap-3">
            <Button asChild size="lg">
              <AppLink href="/jobs">
                {t("find")}
                <ArrowLeft aria-hidden className="ltr:rotate-180" />
              </AppLink>
            </Button>
            <Button asChild size="lg" variant="outline">
              <a href={`/api/auth/login?returnTo=${locale === "en" ? "/en" : ""}/tracker`}><KanbanSquare aria-hidden /> {t("track")}</a>
            </Button>
          </div>
        </div>
        <ProductFigure />
      </section>
      <ProductGuide fa={locale === "fa"} />
      <ul className="grid w-full gap-6 border-t border-line pt-8 sm:grid-cols-2 lg:grid-cols-4">
        {points.map(({ Icon, title, body }) => (
          <li key={title} className="grid content-start gap-3">
            <Icon aria-hidden className="text-product-fg" />
            <div>
              <h2 className="font-semibold">{title}</h2>
              <p className="mt-1 text-sm text-muted">{body}</p>
            </div>
          </li>
        ))}
      </ul>
      <GuideArt locale={locale === "fa" ? "fa" : "en"} />
      <footer className="mt-10 flex flex-wrap gap-5 border-t border-line pt-6 text-sm text-muted">
        <AppLink href="/privacy" className="hover:text-fg">{t("privacy")}</AppLink>
        <AppLink href="/terms" className="hover:text-fg">{t("terms")}</AppLink>
        <AppLink href="/docs" className="hover:text-fg">{t("docs")}</AppLink>
      </footer>
    </main>
  );
}
