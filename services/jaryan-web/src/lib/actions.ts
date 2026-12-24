import "server-only";
import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import { getTranslations } from "next-intl/server";
import type { ActionResult } from "./action-result";
import { isProblem, problemCode } from "./api/client";
import type { ApiResult } from "./api/server";

/**
 * Turn an API answer into an {@link ActionResult}: success refreshes the page's server data, a problem
 * keeps the API's localized title, one sentence on what to do next and the fields that were rejected.
 */
export async function settle<T>(result: ApiResult<T>, message?: string): Promise<ActionResult<T>> {
  const { data, error, response } = result;
  if (response.status === 401) redirect("/api/auth/refresh");
  if (response.ok) {
    refresh();
    return { ok: true, data, message };
  }
  const t = await getTranslations("errors");
  const problem = isProblem(error) ? error : undefined;
  const code = problemCode(problem);
  const fields: Record<string, string> = {};
  const issues: unknown[] = Array.isArray(problem?.errors) ? problem.errors : [];
  for (const issue of issues) {
    if (!issue || typeof issue !== "object" || !("loc" in issue) || !Array.isArray(issue.loc)) continue;
    // ["body", "filters", "skills", 0] belongs to the last named part
    const name = issue.loc.findLast((part: unknown): part is string => typeof part === "string" && part !== "body");
    if (name) fields[name] = t("invalidField");
  }
  const invalid = Object.keys(fields).length > 0;
  return {
    ok: false,
    error: {
      status: response.status,
      title: invalid ? t("invalid") : (problem?.title ?? t("genericTitle")),
      detail: code && t.has(`next.${code}`) ? t(`next.${code}`) : problem ? undefined : t("genericBody"),
      code,
      fields: invalid ? fields : undefined,
    },
  };
}
