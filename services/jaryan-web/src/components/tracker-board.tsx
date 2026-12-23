"use client";

import { Badge } from "@resana/ui/badge";
import { Kanban } from "@resana/ui/kanban";
import { toast } from "@resana/ui/toast";
import { CalendarClock, Lock } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useOptimistic, useTransition } from "react";
import type { components } from "@/lib/api/schema";
import { formatter } from "@/lib/format";
import { moveCard } from "@/lib/mutations";
import { type Lane, laneName, laneOf } from "@/lib/pipeline";
import { AppLink } from "./app-link";

export type Card = components["schemas"]["TrackerItemResponse"];

/** Cards by stage. A move shows at once and goes back if the server refuses it. */
export function TrackerBoard({ cards, lanes }: { cards: Card[]; lanes: Lane[] }) {
  const t = useTranslations("tracker");
  const f = formatter(useLocale());
  const [, start] = useTransition();
  const [shown, place] = useOptimistic(cards, (state, move: { id: string; lane: Lane }) =>
    state.map((card) => (card.id === move.id ? { ...card, stage: move.lane.stage, lane: move.lane.key } : card)),
  );
  const move = (id: string, key: string) => {
    const card = shown.find((item) => item.id === id);
    const lane = lanes.find((item) => item.key === key);
    if (!card || !lane || laneOf(card, lanes).key === key) return;
    if (card.read_only) {
      toast({ title: t("readOnlyTitle"), description: t("readOnlyBody"), tone: "danger" });
      return;
    }
    start(async () => {
      place({ id, lane });
      const form = new FormData();
      form.set("id", id);
      form.set("version", String(card.version));
      form.set("lane", key);
      const result = await moveCard(form);
      if (result.ok) toast({ title: t("moved", { title: card.title, stage: laneName(lane, t) }), tone: "success" });
      else toast({ title: result.error.title, description: result.error.detail ?? undefined, tone: "danger" });
    });
  };
  return (
    <Kanban
      emptyText={t("laneEmpty")}
      onMove={move}
      columns={lanes.map((lane) => ({
        id: lane.key,
        title: laneName(lane, t),
        tone: lane.tone,
        cards: shown
          .filter((card) => laneOf(card, lanes).key === lane.key)
          .map((card) => ({
            id: card.id,
            label: card.title,
            content: (
              <div className="grid gap-1.5 pe-8 text-sm">
                <AppLink href={`/tracker/${card.id}`} className="font-medium underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring">
                  <bdi>{card.title}</bdi>
                </AppLink>
                {card.company_name ? <bdi className="text-muted">{card.company_name}</bdi> : null}
                {card.interview_at ? (
                  <span className="inline-flex items-center gap-1.5 text-xs">
                    <CalendarClock aria-hidden className="size-3.5" /> {f.dateTime(card.interview_at)}
                  </span>
                ) : card.applied_at ? (
                  <span className="text-xs text-muted">{t("appliedOn", { date: f.date(card.applied_at) })}</span>
                ) : null}
                {card.next_action_at ? <span className="text-xs text-muted">{t("nextOn", { date: f.dateTime(card.next_action_at) })}</span> : null}
                {card.read_only ? (
                  <Badge>
                    <Lock aria-hidden /> {t("readOnly")}
                  </Badge>
                ) : null}
              </div>
            ),
          })),
      }))}
    />
  );
}
