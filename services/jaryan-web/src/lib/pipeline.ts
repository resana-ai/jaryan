import type { components } from "./api/schema";
import { STAGES } from "./stages";

export type Lane = components["schemas"]["LaneResponse"];
export type OwnField = components["schemas"]["OwnFieldResponse"];
type Placed = Pick<components["schemas"]["TrackerItemResponse"], "stage" | "lane">;
/** Reads "stage.…" of the "tracker" messages. */
type StageName = (key: `stage.${(typeof STAGES)[number]}`) => string;

export const TONES = ["neutral", "info", "success", "warning", "danger"] as const;
export const KINDS = ["text", "number", "date", "link", "choice"] as const;
export const MAX_LANES = 14;
export const MAX_FIELDS = 12;

/** Where a card stands: its own lane, or the first lane of its stage when it has none (an event moved it). */
export const laneOf = (card: Placed, lanes: readonly Lane[]): Lane =>
  lanes.find((lane) => lane.key === card.lane && lane.stage === card.stage) ?? (lanes.find((lane) => lane.stage === card.stage) as Lane);

export const laneName = (lane: Pick<Lane, "name" | "stage">, t: StageName) => lane.name ?? t(`stage.${lane.stage}`);
