import "server-only";
import { cache } from "react";
import { api } from "./api/client";
import { unwrap } from "./api/server";
import { getMe } from "./session";

/** The postings the signed-in person has saved; empty for everybody else. */
export const savedIds = cache(async (): Promise<Set<string>> => {
  if (!(await getMe())) return new Set();
  const { items } = unwrap(await (await api()).GET("/v1/me/saved", { params: { query: { status: "all" } } }));
  return new Set(items.map((item) => item.job_id));
});
