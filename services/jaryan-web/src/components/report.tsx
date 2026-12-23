import { Funnel } from "@resana/ui/chart";
import { EmptyState } from "@resana/ui/empty-state";
import { Table, TBody, TD, TH, THead, TR } from "@resana/ui/table";
import { CalendarDays, ChartNoAxesColumn, FileUser, Radio } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { unwrap } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { formatter } from "@/lib/format";
import { Section } from "./parts";
import styles from "./report.module.css";

type Row = components["schemas"]["Row"];
const ICONS = { source: Radio, resume: FileUser, week: CalendarDays };
const COUNTS = ["applied", "replied", "interviews", "offers"] as const;

/** What came of the person's own applications. Counts, no percentages: a handful of cards proves no rate. */
export async function TrackerReport() {
  const t = await getTranslations("report");
  const f = formatter(await getLocale());
  const report = unwrap(await (await api()).GET("/v1/me/tracker-report"));
  if (!report.total.applied) return <EmptyState product={BRAND_ID} art="document" title={t("emptyTitle")} description={t("emptyBody")} />;
  const table = (id: "source" | "resume" | "week", rows: Row[]) => (
    <Section Icon={ICONS[id]} title={t(`by.${id}`)} description={id === "resume" ? t("resumeHint") : undefined}>
      <Table aria-label={t(`by.${id}`)} className={styles.breakdown}>
        <THead>
          <TR>
            <TH scope="col">{t(`name.${id}`)}</TH>
            {COUNTS.map((key) => (
              <TH key={key} scope="col">{t(key)}</TH>
            ))}
          </TR>
        </THead>
        <TBody>
          {rows.map((row) => (
            <TR key={row.name ?? "-"}>
              <TD mobileLabel={t(`name.${id}`)}>
                <bdi>{row.name ? (id === "week" ? f.date(row.name) : row.name) : t(`unknown.${id}`)}</bdi>
              </TD>
              {COUNTS.map((key) => (
                <TD key={key} mobileLabel={t(key)}>{f.number(row[key])}</TD>
              ))}
            </TR>
          ))}
        </TBody>
      </Table>
    </Section>
  );
  return (
    <div className={styles.report}>
      <Section Icon={ChartNoAxesColumn} title={t("title")} description={t("body")}>
        <Funnel caption={t("title")} stages={COUNTS.map((key) => ({ label: t(key), value: report.total[key], display: f.number(report.total[key]) }))} />
      </Section>
      {table("source", report.by_source)}
      {table("resume", report.by_resume)}
      {table("week", report.by_week)}
    </div>
  );
}
