import { Alert } from "@resana/ui/alert";
import { useTranslations } from "next-intl";

/** Why a posting needs care, with the words of the posting that say so. */
export function Care({ warnings }: { warnings: { rule: string; quote: string }[] }) {
  const t = useTranslations("job");
  return (
    <Alert tone="warning" title={t("careTitle")}>
      <p>{t("careBody")}</p>
      {warnings.length ? (
        <ul className="mt-3 grid gap-2">
          {warnings.map((found) => (
            <li key={found.rule}>
              <span className="font-medium">{t.has(`rule.${found.rule}` as "rule.fee_en") ? t(`rule.${found.rule}` as "rule.fee_en") : t("ruleOther")}</span>{" "}
              <q dir="auto">{found.quote}</q>
            </li>
          ))}
        </ul>
      ) : null}
    </Alert>
  );
}
