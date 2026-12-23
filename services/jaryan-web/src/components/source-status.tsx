import { CircleCheck, Clock3, TriangleAlert } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import type { components } from "@/lib/api/schema";
import { formatter } from "@/lib/format";
import { Disclosure } from "./parts";

type Source = components["schemas"]["SourceState"];
const states = {
  waiting: "waiting", needs_words: "words", needs_agreement: "agreement", sign_in: "signIn",
  not_for_keys: "personal", not_connected: "apart", unavailable: "silent", missing: "missing",
  denied: "denied", slow: "slow", busy: "busy", expired: "expired", access_expired: "expired",
  region_unavailable: "region", region_blocked: "region", missing_tool: "missingTool",
  provider_error: "silent",
} as const;
export const answered = (s: Source) => s.state === "ok" || s.state === "no_results";

export function SourceStatus({ sources, now }: { sources: Source[]; now: number }) {
  const t = useTranslations("wider");
  const jobs = useTranslations("jobs");
  const f = formatter(useLocale());
  if (!sources.length) return null;
  const read = sources.filter(answered).length;
  return (
    <Disclosure title={t("coverage", { read, total: sources.length })} open={!read} description={t("whereBody")}>
      <ul className="grid gap-3 text-sm">
        {sources.map((source, index) => {
          const state = Object.hasOwn(states, source.state) ? states[source.state as keyof typeof states] : "unknown";
          const ok = answered(source);
          const Icon = ok ? CircleCheck : state === "waiting" ? Clock3 : TriangleAlert;
          const last = source.fetched_at && Number.isFinite(Date.parse(source.fetched_at)) ? source.fetched_at : null;
          return (
            <li key={`${source.id}-${index}`} className="grid gap-1 border-b border-line pb-3 last:border-0 last:pb-0">
              <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
                <span className="flex items-center gap-2 font-medium">
                  <Icon aria-hidden className="size-4 shrink-0" /><bdi>{source.name}</bdi>
                </span>
                {ok ? <span>{jobs("count", { count: source.count })}</span> : null}
                {!ok && source.count ? <span>{t("cached", { count: source.count })}</span> : null}
              </div>
              {!ok ? <p>{t(`state.${state}`)}</p> : null}
              {!ok && source.id === "jobinja" ? <p className="text-muted">{t("jobinjaRegion")}</p> : null}
              {last ? <time dateTime={last} className="text-xs text-muted">{t("readAt", { time: f.dateTime(last) })} · {f.ago(last, now)}</time> : null}
            </li>
          );
        })}
      </ul>
    </Disclosure>
  );
}
