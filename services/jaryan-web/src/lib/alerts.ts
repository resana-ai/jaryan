import "server-only";
import { notFound } from "next/navigation";
import type { AlertValues } from "@/components/alert-form";
import { api } from "./api/client";
import type { components } from "./api/schema";
import { unwrap } from "./api/server";
import { addressOf, filtersOf } from "./jobs";
import type { Search } from "./page";

type Alert = components["schemas"]["AlertResponse"];

/** Cities that have open postings now, to choose from. */
export const cities = async () => unwrap(await (await api()).GET("/v1/jobs", { params: { query: { page_size: 1 } } })).facets.cities ?? [];

const words = (value: unknown) => (Array.isArray(value) ? value.join("، ") : "");

export const fresh = (sp: Search): AlertValues => ({
  address: addressOf([sp.q ?? []].flat()[0]?.slice(0, 200), filtersOf(sp)),
  frequency: "daily",
  channels: ["in_app"],
  daily_hour: "09:00",
  weekly_day: "saturday",
  negative_titles: "",
  negative_employers: "",
});

const SEARCH_ID = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

/** The link carries a reference only. The destination resolves the signed-in person's criteria. */
export function reviewAlertLink(key: string): string {
  const prefix = "search_alert:";
  const id = key.startsWith(prefix) ? key.slice(prefix.length) : "";
  return SEARCH_ID.test(id) ? `/alerts/new?saved=${id}` : "/jobs";
}

export async function initialAlert(sp: Search): Promise<AlertValues> {
  if (sp.saved === undefined) return fresh(sp);
  if (typeof sp.saved !== "string" || !SEARCH_ID.test(sp.saved)) notFound();
  const searches = unwrap(await (await api()).GET("/v1/me/searches"));
  const item = searches.find(({ id }) => id === sp.saved);
  if (!item) notFound();
  return {
    ...fresh({}),
    name: item.name,
    address: addressOf(item.query, item.filters),
    negative_titles: words(item.filters.negative_titles),
    negative_employers: words(item.filters.negative_employers),
  };
}

export const valuesOf = (alert: Alert): AlertValues => ({
  id: alert.id,
  name: alert.name,
  address: addressOf(alert.query, alert.filters),
  frequency: alert.frequency,
  channels: alert.channels,
  daily_hour: alert.daily_hour ?? "09:00",
  weekly_day: alert.weekly_day ?? "saturday",
  negative_titles: words(alert.filters.negative_titles),
  negative_employers: words(alert.filters.negative_employers),
});
