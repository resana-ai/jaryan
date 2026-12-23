import { Badge, type BadgeTone } from "@resana/ui/badge";
import { useTranslations } from "next-intl";

const TONES: Record<string, BadgeTone> = {
  // sources
  pending_review: "warning",
  active: "product",
  // reviews
  pending: "warning",
  in_review: "info",
  need_info: "warning",
  escalated: "danger",
  critical: "danger",
  high: "warning",
  // reminders and claims
  scheduled: "info",
  failed: "danger",
  verified: "product",
};

/** A state as a badge with its Persian or English label; what waits is a warning, an ending is neutral. */
export function Status({ value }: { value: string }) {
  const t = useTranslations("status");
  return (
    <Badge tone={TONES[value] ?? "neutral"} dot>
      {t.has(value) ? t(value) : value}
    </Badge>
  );
}
