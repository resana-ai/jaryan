import "server-only";
import { cookies } from "next/headers";
import { getLocale } from "next-intl/server";
import createClient from "openapi-fetch";
import { ORG_COOKIE, SESSION_COOKIE } from "../constants";
import { env } from "../env";
import type { paths } from "./schema";
import type { paths as SourcesPaths } from "./sources";

/** Server only: the access token stays in an httpOnly cookie and never reaches JS. */
async function headers(): Promise<Record<string, string>> {
  const jar = await cookies();
  const token = jar.get(SESSION_COOKIE)?.value;
  const org = jar.get(ORG_COOKIE)?.value;
  const sent: Record<string, string> = { "Accept-Language": await getLocale() };
  if (token) sent.Authorization = `Bearer ${token}`;
  if (org) sent["X-Resana-Org"] = org;
  return sent;
}

/** Typed client of jaryan-api, generated from its contract. */
export async function api() {
  return createClient<paths>({ baseUrl: env().API_INTERNAL_URL, headers: await headers() });
}

/** Typed client of the sources service: everything under /v1/sources and /v1/ops/sources except /v1/sources/stats. */
export async function sourcesApi() {
  return createClient<SourcesPaths>({ baseUrl: env().SOURCES_INTERNAL_URL, headers: await headers() });
}

/** RFC 9457 problem body of both services; `type` ends with the machine-readable name. */
export interface Problem {
  type: string;
  title: string;
  status: number;
  detail?: string | null;
  errors?: { loc: (string | number)[]; msg: string; type: string }[];
  [extra: string]: unknown;
}

export function isProblem(value: unknown): value is Problem {
  return typeof value === "object" && value !== null && "type" in value && "status" in value;
}

/** "https://jaryan.resana.ai/problems/already-saved" → "already-saved" */
export const problemCode = (problem: Problem | undefined) => problem?.type.split("/").at(-1);
