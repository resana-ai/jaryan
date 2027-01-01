import { toLatinDigits } from "@resana/ui/format";
import type { components } from "./api/schema";
import { latin } from "./form";
import type { Search } from "./page"; // a type only: page.ts itself is for the server

export type JobCard = components["schemas"]["JobCard"];
export type JobFilters = components["schemas"]["JobFilters"];

export const REMOTE = ["onsite", "hybrid", "remote"] as const;
export const EMPLOYMENT = ["full_time", "part_time", "contract", "freelance", "internship"] as const;
export const SENIORITY = ["intern", "junior", "mid", "senior", "lead"] as const;
export const WITHIN = ["24h", "3d", "7d", "30d"] as const;
export const SORTS = ["relevance", "date_desc", "date_asc", "salary_desc", "salary_asc"] as const;
export const PAGE_SIZE = 20;
export const QUERY_LIST_LIMIT = 20;
export const SKILL_LIMIT = 30;

/** Everything that narrows a search, as it stands in the address. */
export const FILTER_KEYS = ["city", "remote", "type", "level", "skill", "pay", "within", "company"] as const;

const all = (sp: Search, key: string) => [sp[key] ?? []].flat().filter(Boolean).slice(0, key === "skill" ? SKILL_LIMIT : QUERY_LIST_LIMIT);
const known = <T extends string>(values: readonly string[], allowed: readonly T[]) => values.filter((v): v is T => (allowed as readonly string[]).includes(v));
const one = <T extends string>(sp: Search, key: string, allowed: readonly T[]) => known(all(sp, key), allowed)[0];

/** Toman a month, as people type it, to the rials the API stores. */
export const rials = (toman: string | undefined) => {
  const value = toLatinDigits(toman?.trim() ?? "");
  const parts = /^(\d+|\d{1,3}([,٬ \u00a0\u202f])\d{3}(?:\2\d{3})*)(?:[.٫](\d))?$/u.exec(value);
  if (!parts) return undefined;
  const whole = latin(parts[1]!);
  const amount = Number(whole) * 10 + Number(parts[3] ?? 0);
  return whole.length <= 12 && amount > 0 ? amount : undefined;
};

/** The filters of an address (`?city=تهران&remote=remote`) as the API knows them; unknown values are dropped. */
export function filtersOf(sp: Search): JobFilters {
  const filters: JobFilters = {
    location_city: all(sp, "city"),
    remote_mode: known(all(sp, "remote"), REMOTE),
    employment_type: known(all(sp, "type"), EMPLOYMENT),
    seniority_level: known(all(sp, "level"), SENIORITY),
    skills: all(sp, "skill"),
    salary_min: rials(all(sp, "pay")[0]),
    posted_within: one(sp, "within", WITHIN),
    company: all(sp, "company")[0],
  };
  return Object.fromEntries(Object.entries(filters).filter(([, v]) => v !== undefined && !(Array.isArray(v) && !v.length)));
}

/** The search of an address given as text ("q=طراح&city=تهران"). */
export function searchOf(address: string): Search {
  const search: Search = {};
  for (const key of new Set(new URLSearchParams(address).keys())) search[key] = new URLSearchParams(address).getAll(key);
  return { ...search, q: new URLSearchParams(address).get("q")?.trim().slice(0, 200) || undefined };
}

/** The other way: the filters of an alert as an address of the search page. */
export function addressOf(query: string | null | undefined, filters: Record<string, unknown>): string {
  const params = new URLSearchParams();
  if (query) params.set("q", query);
  const add = (key: string, value: unknown) => {
    for (const v of [value ?? []].flat()) params.append(key, String(v));
  };
  add("city", filters.location_city);
  add("remote", filters.remote_mode);
  add("type", filters.employment_type);
  add("level", filters.seniority_level);
  add("skill", filters.skills);
  if (typeof filters.salary_min === "number") params.set("pay", String(filters.salary_min / 10));
  add("within", filters.posted_within);
  add("company", filters.company);
  return params.toString();
}

export const sortOf = (sp: Search) => one(sp, "sort", SORTS);

export const pageOf = (sp: Search) => {
  const page = Number(all(sp, "page")[0]);
  return Number.isInteger(page) && page > 0 && page <= 500 ? page : 1;
};

/** How old a posting is: today, this week, this month or older. Decides how it is marked. */
export function freshness(iso: string, now: number): "new" | "week" | "month" | "old" {
  const days = (now - Date.parse(iso)) / 86_400_000;
  return days < 1 ? "new" : days < 7 ? "week" : days < 30 ? "month" : "old";
}

/** Only web addresses may become links. */
export const webUrl = (value: string | null | undefined) => (value && /^https?:\/\//i.test(value) ? value : undefined);
