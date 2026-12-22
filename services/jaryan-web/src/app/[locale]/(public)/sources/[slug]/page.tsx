import { Badge } from "@resana/ui/badge";
import { Button } from "@resana/ui/button";
import { Check, Info, LogIn, Settings, ShieldCheck } from "lucide-react";
import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { notFound } from "next/navigation";
import { ActionButton } from "@/components/action-form";
import { AppLink } from "@/components/app-link";
import { ClaimForm, ClaimSteps } from "@/components/claim";
import { Head } from "@/components/intro";
import { Facts, Section } from "@/components/parts";
import { sourcesApi } from "@/lib/api/client";
import { optional, unwrap } from "@/lib/api/server";
import { formatter } from "@/lib/format";
import { verifyClaim } from "@/lib/mutations";
import { pageLocale } from "@/lib/page";
import { getMe } from "@/lib/session";

interface Props {
  params: Promise<{ locale: string; slug: string }>;
}

async function load(params: Props["params"]) {
  const { slug } = await params;
  if (!/^[a-z0-9][a-z0-9-]{1,98}$/.test(slug)) notFound();
  return unwrap(await (await sourcesApi()).GET("/v1/sources/{slug}", { params: { path: { slug } } }));
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: (await load(params)).name };
}

export default async function SourcePage({ params }: Props) {
  const f = formatter(await pageLocale(params));
  const t = await getTranslations("sources");
  const [source, me] = await Promise.all([load(params), getMe()]);
  const claim =
    me && !source.claimed
      ? optional(await (await sourcesApi()).GET("/v1/sources/{source_id}/claim/status", { params: { path: { source_id: source.id } } }))
      : null;
  const mine = me && source.claimed ? unwrap(await (await sourcesApi()).GET("/v1/sources/mine")).some((own) => own.id === source.id) : false;
  const channel = source.kind === "telegram" || source.kind === "bale";
  const methods = [...(channel && source.channel_handle ? ["channel_code"] : []), ...(source.domain ? ["dns_txt", "well_known", "email_domain"] : [])];
  return (
    <>
      <Head
        back={{ label: t("title"), href: "/sources" }}
        title={<bdi>{source.name}</bdi>}
        description={t(`kind.${source.kind}`)}
        meta={source.claimed ? <Badge tone="product">{t("claimed")}</Badge> : null}
      />
      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
        <Section Icon={Info} title={t("about")}>
          <Facts
            items={[
              [t("address"), <bdi key="a" dir="ltr">{source.domain ?? (source.channel_handle ? `@${source.channel_handle}` : "—")}</bdi>],
              [t("openJobs"), f.number(source.active_jobs)],
            ]}
          />
          <p className="text-sm text-muted">{t("howRead")}</p>
        </Section>
        <Section Icon={ShieldCheck} title={t("ownTitle")} description={mine ? t("ownDone") : source.claimed ? t("ownTaken") : t("ownBody")}>
          {mine ? (
            <Button asChild variant="outline" className="justify-self-start">
              <AppLink href="/my-sources"><Settings aria-hidden /> {t("manage")}</AppLink>
            </Button>
          ) : source.claimed ? null : !me ? (
            <Button asChild variant="outline" className="justify-self-start">
              <a href={`/api/auth/login?returnTo=${encodeURIComponent(`${f.locale === "en" ? "/en" : ""}/sources/${source.slug}`)}`}><LogIn aria-hidden /> {t("signInToClaim")}</a>
            </Button>
          ) : !methods.length ? (
            <p className="text-sm text-muted">{t("noMethod")}</p>
          ) : (
            <>
              {claim?.status === "pending" ? (
                <>
                  <ClaimSteps id={source.id} method={claim.claim_method} steps={claim.steps} until={f.dateTime(claim.expires_at)} />
                  {claim.claim_method === "email_domain" ? null : (
                    <ActionButton action={verifyClaim} fields={{ id: source.id }} success={t("verified")} className="justify-self-start">
                      <Check aria-hidden /> {t("check")}
                    </ActionButton>
                  )}
                </>
              ) : claim?.status === "expired" ? (
                <p className="text-sm text-muted">{t("expired")}</p>
              ) : null}
              <ClaimForm key={claim?.claim_id ?? "new"} id={source.id} domain={source.domain} methods={methods} again={claim?.status === "pending"} />
            </>
          )}
        </Section>
      </div>
    </>
  );
}
