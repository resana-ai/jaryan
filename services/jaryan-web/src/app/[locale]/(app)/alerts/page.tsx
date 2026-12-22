import { Alert } from "@resana/ui/alert";
import { Badge } from "@resana/ui/badge";
import { Button } from "@resana/ui/button";
import { EmptyState } from "@resana/ui/empty-state";
import { Pause, Pencil, Play, Plus, Search, Settings, Trash2 } from "lucide-react";
import { getTranslations } from "next-intl/server";
import { ActionButton } from "@/components/action-form";
import { AppLink } from "@/components/app-link";
import { Intro } from "@/components/intro";
import { Facts, Section } from "@/components/parts";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { formatter } from "@/lib/format";
import { addressOf } from "@/lib/jobs";
import { deleteAlert, switchAlert } from "@/lib/mutations";
import { pageLocale, type PageProps, rightNow, titled } from "@/lib/page";

export const generateMetadata = titled("alerts");

export default async function AlertsPage({ params }: PageProps) {
  const f = formatter(await pageLocale(params));
  const t = await getTranslations("alerts");
  const client = await api();
  const [alerts, plan, settings] = await Promise.all([client.GET("/v1/alerts"), client.GET("/v1/me/entitlements"), client.GET("/v1/settings")]).then(
    ([a, b, c]) => [unwrap(a), unwrap(b), unwrap(c)] as const,
  );
  const now = rightNow();
  const { used, limit } = plan.alerts_instant;
  const add = (
    <Button asChild>
      <AppLink href="/alerts/new">
        <Plus aria-hidden /> {t("newTitle")}
      </AppLink>
    </Button>
  );
  return (
    <>
      <Intro scene="alerts" title={t("title")} description={t("description")} actions={alerts.length ? add : undefined} />
      {settings.comms_enabled ? null : (
        <Alert
          tone="warning"
          className="mb-5"
          title={t("silent")}
          action={
            <Button asChild size="sm" variant="outline">
              <AppLink href="/account"><Settings aria-hidden /> {t("openSettings")}</AppLink>
            </Button>
          }
        />
      )}
      {alerts.length ? (
        <>
          <p className="mb-4 text-sm text-muted">{limit === null ? t("instantUsed", { used: f.number(used) }) : t("instantLimit", { used: f.number(used), limit: f.number(limit) })}</p>
          <div className={`grid gap-4 ${alerts.length > 1 ? "lg:grid-cols-2" : ""}`}>
            {alerts.map((alert) => {
              const address = addressOf(alert.query, alert.filters);
              return (
                <Section
                  key={alert.id}
                  title={<bdi>{alert.name}</bdi>}
                  description={f.list([
                    alert.frequency === "instant"
                      ? t("frequency.instant")
                      : alert.frequency === "daily"
                        ? t("everyDay", { hour: f.digits(alert.daily_hour ?? "") })
                        : t("everyWeek", { day: t(`week.${alert.weekly_day ?? "saturday"}`), hour: f.digits(alert.daily_hour ?? "") }),
                    ...alert.channels.map((channel) => t(`channel.${channel}`)),
                  ])}
                  actions={<Badge tone={alert.active ? "product" : "neutral"} dot>{alert.active ? t("on") : t("off")}</Badge>}
                >
                  <Facts
                    items={[
                      [t("found"), f.number(alert.matches_count)],
                      [t("lastFound"), alert.last_matched_at ? f.ago(alert.last_matched_at, now) : t("never")],
                      [t("lastSent"), alert.last_delivered_at ? f.ago(alert.last_delivered_at, now) : t("never")],
                      [t("perWeek"), alert.estimated_weekly_matches === null ? "—" : f.number(alert.estimated_weekly_matches)],
                    ]}
                  />
                  <div className="flex flex-wrap gap-2">
                    <Button asChild size="sm" variant="outline">
                      <AppLink href={`/jobs${address ? `?${address}` : ""}`}>
                        <Search aria-hidden /> {t("seeJobs")}
                      </AppLink>
                    </Button>
                    <Button asChild size="sm" variant="outline">
                      <AppLink href={`/alerts/${alert.id}`}>
                        <Pencil aria-hidden /> {t("edit")}
                      </AppLink>
                    </Button>
                    <ActionButton key={String(alert.active)} action={switchAlert} fields={{ id: alert.id, active: String(!alert.active) }} success={alert.active ? t("paused") : t("resumed")} size="sm" variant="outline">
                      {alert.active ? <Pause aria-hidden /> : <Play aria-hidden />} {alert.active ? t("pause") : t("resume")}
                    </ActionButton>
                    <ActionButton
                      action={deleteAlert}
                      fields={{ id: alert.id }}
                      success={t("deleted")}
                      size="sm"
                      variant="ghost"
                      confirm={{ title: t("deleteTitle", { name: alert.name }), description: t("deleteBody"), label: t("delete"), tone: "danger" }}
                    >
                      <Trash2 aria-hidden /> {t("delete")}
                    </ActionButton>
                  </div>
                </Section>
              );
            })}
          </div>
        </>
      ) : (
        <EmptyState product={BRAND_ID} art="inbox" title={t("emptyTitle")} description={t("emptyBody")} actions={add} />
      )}
    </>
  );
}
