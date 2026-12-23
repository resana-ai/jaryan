import { ThumbsDown, Undo2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { dismissJob, undismissJob } from "@/lib/mutations";
import { ActionButton, ActionForm, SubmitButton } from "./action-form";
import { SelectField } from "./form-field";
import { Disclosure } from "./parts";

const WHY = ["", "place", "pay", "level", "company", "other"] as const;

/** "Not for me": the posting stays public, and no alert brings it to this person again. */
export function NotForMe({ id, dismissed }: { id: string; dismissed: boolean }) {
  const t = useTranslations("notForMe");
  if (dismissed) {
    return (
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-line bg-surface px-5 py-3 text-sm">
        <span>{t("done")}</span>
        <ActionButton action={undismissJob} fields={{ id }} success={t("undone")} variant="ghost" size="sm">
          <Undo2 aria-hidden /> {t("undo")}
        </ActionButton>
      </div>
    );
  }
  return (
    <Disclosure title={t("title")} description={t("body")}>
      <ActionForm action={dismissJob} success={t("done")} className="grid gap-3">
        <input type="hidden" name="id" value={id} />
        <SelectField name="reason" label={t("why")} options={WHY.map((value) => ({ value, label: t(`reason.${value || "none"}`) }))} />
        <SubmitButton variant="outline" className="justify-self-start">
          <ThumbsDown aria-hidden /> {t("send")}
        </SubmitButton>
      </ActionForm>
    </Disclosure>
  );
}
