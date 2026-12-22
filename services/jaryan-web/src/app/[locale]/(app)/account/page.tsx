import { Button } from "@resana/ui/button";
import { Progress } from "@resana/ui/progress";
import { SwitchField } from "@resana/ui/switch";
import { ArrowUpRight, BadgeCheck, Building2, CalendarDays, Download, Link2, Plug, Save, Trash2 } from "lucide-react";
import { getTranslations } from "next-intl/server";
import { ActionButton, ActionForm, SubmitButton } from "@/components/action-form";
import { CalendarFeed } from "@/components/calendar-feed";
import { SelectField, TextField } from "@/components/form-field";
import { Intro } from "@/components/intro";
import { Section } from "@/components/parts";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/server";
import { env } from "@/lib/env";
import { formatter } from "@/lib/format";
import { chooseWorkspace, deleteMyData, saveSettings, switchIntegration } from "@/lib/mutations";
import { pageLocale, type PageProps, titled } from "@/lib/page";
import { getMe } from "@/lib/session";

export const generateMetadata = titled("account");
const ZONES = ["Asia/Tehran", "Asia/Dubai", "Europe/Istanbul", "Europe/Berlin", "Europe/London", "UTC"] as const;

export default async function AccountPage({ params }: PageProps) {
  const f = formatter(await pageLocale(params));
  const t = await getTranslations("account");
  const common = await getTranslations("common");
  const feedText = await getTranslations("feed");
  const client = await api();
  const [me, settings, plan, integrations, feed] = await Promise.all([
    getMe(),
    client.GET("/v1/settings").then(unwrap),
    client.GET("/v1/me/entitlements").then(unwrap),
    client.GET("/v1/me/integrations").then(unwrap),
    client.GET("/v1/me/calendar-feed").then(unwrap),
  ]);
  const limits = [
    { name: t("limitAlerts"), ...plan.alerts_instant },
    { name: t("limitCards"), ...plan.tracker_max_items },
  ];
  return (
    <>
      <Intro scene="account" title={t("title")} description={t("description")} />
      <div className="grid items-start gap-5 lg:grid-cols-2">
        <Section
          title={t("messages")}
          description={t("messagesBody")}
          actions={
            <Button asChild variant="ghost" size="sm">
              <a href={`${env().OIDC_PUBLIC_ISSUER ?? env().OIDC_ISSUER}/account/notifications`} target="_blank" rel="noopener noreferrer">
                {t("where")} <ArrowUpRight aria-hidden />
              </a>
            </Button>
          }
        >
          <ActionForm action={saveSettings} success={common("saved")} className="grid gap-4">
            <SwitchField name="comms_enabled" defaultChecked={settings.comms_enabled} label={t("comms")} description={t("commsBody")} />
            <div className="grid items-start gap-4 sm:grid-cols-2">
              <SelectField
                name="locale"
                label={t("language")}
                defaultValue={settings.locale}
                options={[
                  { value: "fa", label: "فارسی" },
                  { value: "en", label: "English" },
                ]}
              />
              <SelectField name="timezone" label={t("zone")} defaultValue={settings.timezone} options={ZONES.map((zone) => ({ value: zone, label: t(`zones.${zone.replace("/", "_")}`) }))} />
              <TextField name="comms_quiet_hours_start" label={t("quietFrom")} hint={t("quietHint")} defaultValue={f.digits(settings.comms_quiet_hours_start ?? "")} maxLength={5} inputMode="numeric" />
              <TextField name="comms_quiet_hours_end" label={t("quietTo")} defaultValue={f.digits(settings.comms_quiet_hours_end ?? "")} maxLength={5} inputMode="numeric" />
            </div>
            <SubmitButton className="justify-self-start">
              <Save aria-hidden /> {common("save")}
            </SubmitButton>
          </ActionForm>
        </Section>
        <Section Icon={BadgeCheck} title={t("plan")} description={t("planBody")}>
          {limits.map(({ name, used, limit }) => (
            <div key={name} className="grid gap-2">
              <p className="flex justify-between gap-3 text-sm">
                <span>{name}</span>
                <span className="text-muted">{limit === null ? t("unlimited", { used: f.number(used) }) : t("of", { used: f.number(used), limit: f.number(limit) })}</span>
              </p>
              {limit ? <Progress value={Math.min(100, (used / limit) * 100)} aria-label={name} /> : null}
            </div>
          ))}
        </Section>
        <Section Icon={Link2} title={t("integrations")} description={t("integrationsBody")}>
          <ul className="grid gap-4">
            {integrations.map(({ kind, enabled }) => (
              <li key={kind} className="flex items-center justify-between gap-4">
                <div>
                  <p className="text-sm font-medium">{t(`integration.${kind}`)}</p>
                  <p className="text-sm text-muted">{t(`integrationHelp.${kind}`)}</p>
                </div>
                <ActionButton
                  key={String(enabled)}
                  action={switchIntegration}
                  fields={{ kind, on: String(!enabled) }}
                  success={enabled ? t("disconnected") : t("connected")}
                  size="sm"
                  variant="outline"
                  aria-label={`${enabled ? t("disconnect") : t("connect")}: ${t(`integration.${kind}`)}`}
                >
                  <Plug aria-hidden /> {enabled ? t("disconnect") : t("connect")}
                </ActionButton>
              </li>
            ))}
          </ul>
        </Section>
        <Section Icon={CalendarDays} title={feedText("title")} description={feedText("body")}>
          <CalendarFeed on={feed.on} since={feed.since ? f.date(feed.since) : null} />
        </Section>
        <Section Icon={Building2} title={t("workspace")} description={me?.orgs.length ? t("workspaceBody") : t("none")}>
          {me?.orgs.length ? (
            <ActionForm action={chooseWorkspace} success={common("saved")} className="flex flex-wrap items-end gap-3">
              <SelectField name="org_id" label={t("workspace")} defaultValue={me.org_id ?? undefined} options={me.orgs.map((org) => ({ value: org.id, label: org.name }))} className="min-w-56 flex-1" />
              <SubmitButton variant="outline">
                <Save aria-hidden /> {common("save")}
              </SubmitButton>
            </ActionForm>
          ) : null}
        </Section>
        <Section Icon={Download} title={t("export")} description={t("exportBody")}>
          <Button asChild variant="outline" className="justify-self-start">
            {/* a download from the route handler, not a page */}
            <a href="/api/export" download>
              <Download aria-hidden /> {t("export")}
            </a>
          </Button>
        </Section>
        <Section Icon={Trash2} title={t("delete")} description={t("deleteBody")}>
          <ActionButton
            action={deleteMyData}
            variant="danger"
            className="justify-self-start"
            success={t("deleteDone")}
            confirm={{ title: t("delete"), description: t("deleteBody"), label: t("delete"), tone: "danger" }}
          >
            <Trash2 aria-hidden /> {t("delete")}
          </ActionButton>
        </Section>
      </div>
    </>
  );
}
