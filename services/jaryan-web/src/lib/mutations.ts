"use server";

import { toLatinDigits } from "@resana/ui/format";
import { refresh } from "next/cache";
import { cookies } from "next/headers";
import { getLocale, getTranslations } from "next-intl/server";
import { redirect as leave } from "next/navigation";
import { redirect } from "@/i18n/navigation";
import type { ActionResult } from "./action-result";
import { settle } from "./actions";
import { api, sourcesApi } from "./api/client";
import type { components as ApiComponents } from "./api/schema";
import type { components } from "./api/sources";
import { ORG_COOKIE } from "./constants";
import { env } from "./env";
import { flag, int, latin, list, pathId, text } from "./form";
import { addressOf, filtersOf, searchOf } from "./jobs";
import { siblingAddress } from "./vaght";
import { getMe } from "./session";

type Stage = "saved" | "applied" | "interview" | "offer" | "rejected" | "withdrawn";
type SourceSchemas = components["schemas"];
type Method = "channel_code" | "dns_txt" | "well_known" | "email_domain";
type AccessMode = "official_api" | "partnership_feed" | "robots_crawl" | "mtproto_public";

const go = async (href: string) => redirect({ href: href as never, locale: await getLocale() });

/** A day and an hour of Tehran (no summer time since 2022) as one moment; nothing without a day. */
function moment(form: FormData, name: string): string | null {
  const day = text(form, `${name}_day`);
  if (!day) return null;
  return `${day}T${clock(form, `${name}_time`) ?? "09:00"}:00+03:30`;
}

/** "۹:۳۰" → "09:30"; what is not an hour goes on as typed, for the API to refuse. */
function clock(form: FormData, name: string): string | null {
  const typed = text(form, name);
  if (!typed) return null;
  const value = latin(typed);
  return /^\d:\d\d$/.test(value) ? `0${value}` : value;
}

/** A null reminder timestamp is a no-op, but on a tracker card it removes an existing date. */
async function checkTimes(form: FormData, ...names: ("scheduled_at" | "interview_at" | "next_action_at")[]): Promise<ActionResult | null> {
  const issues: Record<string, "missingDay" | "invalidTime"> = {};
  for (const name of names) {
    const hour = text(form, `${name}_time`);
    if (hour && !/^(?:[01]?\d|2[0-3]):[0-5]\d$/.test(toLatinDigits(hour))) {
      issues[`${name}_time`] = "invalidTime";
    }
    if (text(form, `${name}_day`)) continue;
    if (name === "scheduled_at") {
      issues[name] = "missingDay";
    } else if (hour) {
      // Clearing just the date leaves the original hour in its separate input.
      // A new hour with no day, however, must never silently erase a meeting.
      const saved = Date.parse(text(form, `${name}_saved`) ?? "");
      const prior = Number.isFinite(saved) ? new Date(saved + 210 * 60_000).toISOString().slice(11, 16) : null;
      if (clock(form, `${name}_time`) !== prior) issues[name] = "missingDay";
    }
  }
  if (!Object.keys(issues).length) return null;
  const t = await getTranslations("errors");
  const fields = Object.fromEntries(Object.entries(issues).map(([name, key]) => [name, t(key)]));
  return { ok: false, error: { status: 422, title: t("invalid"), fields } };
}

// ---- jobs

export async function saveJob(form: FormData): Promise<ActionResult> {
  return settle(await (await api()).POST("/v1/me/saved", { body: { job_id: pathId(form, "id"), notes: text(form, "notes") } }));
}
export async function unsaveJob(form: FormData): Promise<ActionResult> {
  return settle(await (await api()).DELETE("/v1/me/saved/{job_id}", { params: { path: { job_id: pathId(form, "id") } } }));
}
export async function trackJob(form: FormData): Promise<ActionResult> {
  return settle(await (await api()).POST("/v1/me/tracker", { body: { job_id: pathId(form, "id"), stage: (text(form, "stage") ?? "saved") as Stage } }));
}
/** Not for me: from the job's page, or from a chat message whose button opened it. */
export async function dismissJob(form: FormData): Promise<ActionResult> {
  return settle(
    await (await api()).PUT("/v1/me/saved/dismissed/{job_id}", { params: { path: { job_id: pathId(form, "id") } }, body: { reason: (text(form, "reason") ?? null) as "pay" | null } }),
  );
}
export async function undismissJob(form: FormData): Promise<ActionResult> {
  return settle(await (await api()).DELETE("/v1/me/saved/dismissed/{job_id}", { params: { path: { job_id: pathId(form, "id") } } }));
}
export async function reportJob(form: FormData): Promise<ActionResult> {
  return settle(
    await (await api()).POST("/v1/jobs/{job_id}/reports", {
      params: { path: { job_id: pathId(form, "id") } },
      body: { reason: text(form, "reason") as "scam", description: text(form, "description"), anonymous: flag(form, "anonymous") },
    }),
  );
}

/** A sentence as an address of the search page; null when it could not be read now. */
export async function readSentence(sentence: string): Promise<{ address: string; skipped: string[] } | null> {
  const { data } = await (await api()).POST("/v1/jobs/read-sentence", { body: { text: sentence.trim().slice(0, 300) } });
  return data ? { address: addressOf(data.query, data.filters), skipped: data.skipped } : null;
}
export async function keepSearch(form: FormData): Promise<ActionResult> {
  const search = searchOf(text(form, "address") ?? "");
  return settle(
    await (await api()).POST("/v1/me/searches", { body: { name: text(form, "name") ?? "", query: search.q ? String(search.q) : null, filters: filtersOf(search) } }),
  );
}
export async function forgetSearch(form: FormData): Promise<ActionResult> {
  return settle(await (await api()).DELETE("/v1/me/searches/{search_id}", { params: { path: { search_id: pathId(form, "id") } } }));
}

// ---- alerts

function alertBody(form: FormData) {
  const search = searchOf(text(form, "address") ?? "");
  return {
    name: text(form, "name"),
    query: search.q ? String(search.q) : null,
    filters: { ...filtersOf(search), negative_titles: words(form, "negative_titles"), negative_employers: words(form, "negative_employers") },
    frequency: text(form, "frequency") as "instant" | "daily" | "weekly",
    channels: list(form, "channels"),
    daily_hour: clock(form, "daily_hour") ?? "09:00",
    weekly_day: (text(form, "weekly_day") ?? "saturday") as "saturday",
  };
}
/** "کارآموز، فروش" → two words */
const splitWords = (value: string) => value.split(/[،,\n]/).map((word) => word.trim()).filter(Boolean);
const words = (form: FormData, name: string) => splitWords(text(form, name) ?? "");

export async function createAlert(form: FormData): Promise<ActionResult> {
  const result = await settle(await (await api()).POST("/v1/alerts", { body: alertBody(form) }));
  if (result.ok) await go("/alerts");
  return result;
}
export async function updateAlert(form: FormData): Promise<ActionResult> {
  const result = await settle(
    await (await api()).PATCH("/v1/alerts/{alert_id}", { params: { path: { alert_id: pathId(form, "id") } }, body: alertBody(form) }),
  );
  if (result.ok) await go("/alerts");
  return result;
}
export async function switchAlert(form: FormData): Promise<ActionResult> {
  return settle(
    await (await api()).PATCH("/v1/alerts/{alert_id}", { params: { path: { alert_id: pathId(form, "id") } }, body: { active: flag(form, "active") } }),
  );
}
export async function deleteAlert(form: FormData): Promise<ActionResult> {
  return settle(await (await api()).DELETE("/v1/alerts/{alert_id}", { params: { path: { alert_id: pathId(form, "id") } } }));
}
/** How many postings of the last seven days this search would have caught; null when it cannot be counted now. */
export async function previewAlert(address: string, titles = "", employers = ""): Promise<number | null> {
  const search = searchOf(address);
  const filters = { ...filtersOf(search), negative_titles: splitWords(titles), negative_employers: splitWords(employers) };
  const { data } = await (await api()).POST("/v1/alerts/preview", { body: { query: search.q ? String(search.q) : null, filters } });
  return data?.estimated_weekly_matches ?? null;
}

// ---- tracker

/** The form only displays minutes. Resending an unchanged time would discard seconds and reschedule reminders. */
function changedMoment(form: FormData, name: "interview_at" | "next_action_at") {
  const saved = text(form, `${name}_saved`);
  const next = moment(form, name);
  if (saved && next && Math.floor(Date.parse(saved) / 60_000) === Math.floor(Date.parse(next) / 60_000)) return {};
  return { [name]: next };
}

function cardBody(form: FormData) {
  return {
    applied_at: text(form, "applied_at") ?? null,
    ...changedMoment(form, "interview_at"),
    ...changedMoment(form, "next_action_at"),
    notes: text(form, "notes") ?? null,
    tags: words(form, "tags"),
    contact_name: text(form, "contact_name") ?? null,
    contact_email: text(form, "contact_email") ?? null,
    contact_phone: text(form, "contact_phone") ?? null,
    resume_version: text(form, "resume_version") ?? null,
  };
}
/** "extra.<key>" inputs: the person's own fields. Numbers may be typed with Persian digits. */
function ownFields(form: FormData) {
  const found: Record<string, string> = {};
  const invalid: string[] = [];
  for (const name of new Set(form.keys())) {
    const value = /^extra\.[\w-]+$/.test(name) ? text(form, name) : undefined;
    if (!value) continue;
    const key = name.slice(6);
    if (!form.get(`number.${key}`)) {
      found[key] = value;
      continue;
    }
    // The API stores decimals as strings. Check grouping before removing it and never round via Number.
    const decimal = toLatinDigits(value).replace("٫", ".");
    if (!/^[+-]?(?:(?:\d+|\d{1,3}([,٬ \u00a0\u202f])\d{3}(?:\1\d{3})*)(?:\.\d*)?|\.\d+)$/u.test(decimal)) {
      invalid.push(name);
      continue;
    }
    found[key] = latin(decimal);
  }
  return { found, invalid };
}
/** The whole board, as the editor holds it. */
export async function savePipeline(form: FormData): Promise<ActionResult> {
  let board: { lanes: []; fields: [] };
  try {
    board = JSON.parse(text(form, "board") ?? "") as { lanes: []; fields: [] };
  } catch {
    board = { lanes: [], fields: [] }; // the API says what is wrong with it
  }
  const result = await settle(await (await api()).PUT("/v1/me/pipeline", { body: { lanes: board.lanes, fields: board.fields, version: int(form, "version") ?? 0 } }));
  if (result.ok) await go("/tracker");
  return result;
}
export async function resetPipeline(): Promise<ActionResult> {
  const result = await settle(await (await api()).DELETE("/v1/me/pipeline"));
  if (result.ok) await go("/tracker");
  return result;
}
export async function createCard(form: FormData): Promise<ActionResult> {
  const result = await settle(
    await (await api()).POST("/v1/me/tracker", {
      body: {
        title: text(form, "title"),
        company_name: text(form, "company_name"),
        external_url: text(form, "external_url"),
        lane: text(form, "lane"),
        notes: text(form, "notes"),
        origin: text(form, "origin") === "extension" ? "extension" : "manual",
      },
    }),
  );
  if (result.ok) await go("/tracker");
  return result;
}
export async function updateCard(form: FormData): Promise<ActionResult> {
  const error = await checkTimes(form, "interview_at", "next_action_at");
  if (error) return error;
  const { found, invalid } = ownFields(form);
  if (invalid.length) {
    const t = await getTranslations("errors");
    const fields = Object.fromEntries(invalid.map((name) => [name, t("invalidField")]));
    return { ok: false, error: { status: 422, title: t("invalid"), fields } };
  }
  return settle(
    await (await api()).PATCH("/v1/me/tracker/{item_id}", {
      params: { path: { item_id: pathId(form, "id") } },
      body: { ...cardBody(form), extra: found, version: int(form, "version"), title: text(form, "title"), company_name: text(form, "company_name") ?? null, lane: text(form, "lane") },
    }),
  );
}
export async function moveCard(form: FormData): Promise<ActionResult> {
  const answer = await (await api()).PATCH("/v1/me/tracker/{item_id}", {
    params: { path: { item_id: pathId(form, "id") } },
    body: { version: int(form, "version"), lane: text(form, "lane") },
  });
  if (answer.response.status === 409) refresh(); // somebody else moved it: show the board as it is
  return settle(answer);
}
/** A posting from pasted text or an address, read into fields. Nothing is stored. */
export async function readPosting(form: FormData): Promise<ActionResult<SourceSchemas["PostingRead"]>> {
  const url = text(form, "url");
  return settle(await (await sourcesApi()).POST("/v1/sources/read-posting", { body: url ? { url } : { text: text(form, "text") ?? "" } }));
}
export async function addFile(form: FormData): Promise<ActionResult> {
  const file = form.get("file");
  const body = new FormData();
  if (file instanceof File) body.set("file", file, file.name);
  return settle(
    await (await api()).POST("/v1/me/tracker/{item_id}/files", {
      params: { path: { item_id: pathId(form, "id") } },
      body: body as never, // the contract describes the form; the browser's own FormData carries it
      bodySerializer: (value) => value as never,
    }),
  );
}
export async function deleteFile(form: FormData): Promise<ActionResult> {
  return settle(
    await (await api()).DELETE("/v1/me/tracker/{item_id}/files/{file_id}", { params: { path: { item_id: pathId(form, "id"), file_id: pathId(form, "file") } } }),
  );
}
/** The offer of a card goes to Separ: only an id is in the link, and Separ reads the rest as this same person. */
export async function compareOffer(form: FormData): Promise<ActionResult> {
  const result = await settle(await (await api()).POST("/v1/me/tracker/{item_id}/offer-handover", { params: { path: { item_id: pathId(form, "id") } } }));
  if (!result.ok || !result.data) return result;
  const separ = await siblingAddress("separ", `/offers?from=jaryan&handover=${result.data.id}`);
  if (separ) leave(separ as never);
  return { ok: false, error: { status: 503, title: (await getTranslations("outside"))("separAway") } };
}
export async function hideAdvice(form: FormData): Promise<ActionResult> {
  return settle(await (await api()).POST("/v1/me/advice/hidden", { body: { key: text(form, "key") ?? "" } }));
}
/** Cards from a CSV file; the answer names the rows that were left out. */
export async function importCards(form: FormData): Promise<ActionResult<ApiComponents["schemas"]["Imported"]>> {
  const file = form.get("csv");
  const body = new FormData();
  if (file instanceof File) body.set("file", file, file.name);
  return settle(await (await api()).POST("/v1/me/tracker/import", { body: body as never, bodySerializer: (value) => value as never }));
}
/** A new secret address for a calendar app; the one before it stops working. */
export async function newFeed(): Promise<ActionResult<ApiComponents["schemas"]["Feed"]>> {
  return settle(await (await api()).POST("/v1/me/calendar-feed"));
}
export async function endFeed(): Promise<ActionResult> {
  return settle(await (await api()).DELETE("/v1/me/calendar-feed"));
}
/** A meeting of Vaght becomes the interview of a card. */
export async function linkMeeting(form: FormData): Promise<ActionResult> {
  return settle(
    await (await api()).PUT("/v1/me/tracker/{item_id}/meeting", {
      params: { path: { item_id: pathId(form, "id") } },
      body: { booking_id: pathId(form, "booking_id"), starts_at: text(form, "starts_at") ?? "" },
    }),
  );
}
export async function archiveCard(form: FormData): Promise<ActionResult> {
  const result = await settle(
    await (await api()).DELETE("/v1/me/tracker/{item_id}", { params: { path: { item_id: pathId(form, "id") }, query: { version: int(form, "version") } } }),
  );
  if (result.ok) await go("/tracker");
  return result;
}
export async function restoreCard(form: FormData): Promise<ActionResult> {
  return settle(await (await api()).POST("/v1/me/tracker/{item_id}/restore", { params: { path: { item_id: pathId(form, "id") } } }));
}
export async function createReminder(form: FormData): Promise<ActionResult> {
  const error = await checkTimes(form, "scheduled_at");
  if (error) return error;
  return settle(
    await (await api()).POST("/v1/me/reminders", {
      body: {
        tracker_item_id: text(form, "card"),
        title: text(form, "title"),
        message: text(form, "message"),
        scheduled_at: moment(form, "scheduled_at") ?? "",
        channel: text(form, "channel") ?? "in_app",
      },
    }),
  );
}
export async function moveReminder(form: FormData): Promise<ActionResult> {
  const error = await checkTimes(form, "scheduled_at");
  if (error) return error;
  return settle(
    await (await api()).PATCH("/v1/me/reminders/{reminder_id}", {
      params: { path: { reminder_id: pathId(form, "id") } },
      body: { scheduled_at: moment(form, "scheduled_at") },
    }),
  );
}
export async function deleteReminder(form: FormData): Promise<ActionResult> {
  return settle(await (await api()).DELETE("/v1/me/reminders/{reminder_id}", { params: { path: { reminder_id: pathId(form, "id") } } }));
}

// ---- account

export async function saveSettings(form: FormData): Promise<ActionResult> {
  return settle(
    await (await api()).PATCH("/v1/settings", {
      body: {
        locale: text(form, "locale") as "fa" | "en",
        timezone: text(form, "timezone"),
        comms_enabled: flag(form, "comms_enabled"),
        comms_quiet_hours_start: clock(form, "comms_quiet_hours_start"),
        comms_quiet_hours_end: clock(form, "comms_quiet_hours_end"),
      },
    }),
  );
}
export async function switchIntegration(form: FormData): Promise<ActionResult> {
  const client = await api();
  const params = { path: { kind: text(form, "kind") as "core_applications" } }; // the API refuses any other word
  return settle(
    flag(form, "on") ? await client.PUT("/v1/me/integrations/{kind}", { params }) : await client.DELETE("/v1/me/integrations/{kind}", { params }),
  );
}
export async function chooseWorkspace(form: FormData): Promise<ActionResult> {
  const org = pathId(form, "org_id");
  const me = await getMe();
  if (!me?.orgs.some((o) => o.id === org)) {
    const t = await getTranslations("errors");
    return { ok: false, error: { status: 403, title: t("notYourWorkspace") } };
  }
  (await cookies()).set(ORG_COOKIE, org, {
    httpOnly: true,
    secure: env().APP_URL.startsWith("https://"),
    sameSite: "lax",
    path: "/",
    maxAge: 365 * 86400,
  });
  return { ok: true };
}
export async function deleteMyData(): Promise<ActionResult> {
  return settle(await (await api()).DELETE("/v1/me"));
}

// ---- owners of sources

export async function claimSource(form: FormData): Promise<ActionResult> {
  const method = text(form, "claim_method") as Method;
  return settle(
    await (await sourcesApi()).POST("/v1/sources/{source_id}/claim", {
      params: { path: { source_id: pathId(form, "id") } },
      body: { claim_method: method, mailbox: method === "email_domain" ? (text(form, "mailbox") as "admin") : null },
    }),
  );
}
export async function verifyClaim(form: FormData): Promise<ActionResult> {
  return settle(
    await (await sourcesApi()).POST("/v1/sources/{source_id}/claim/verify", {
      params: { path: { source_id: pathId(form, "id") } },
      body: { code: text(form, "code") },
    }),
  );
}
export async function withdrawSource(form: FormData): Promise<ActionResult> {
  return settle(
    await (await sourcesApi()).POST("/v1/sources/{source_id}/opt-out", {
      params: { path: { source_id: pathId(form, "id") } },
      body: { reason: text(form, "reason") },
    }),
  );
}

// ---- staff

export async function takeReview(form: FormData): Promise<ActionResult> {
  return settle(
    await (await api()).POST("/v1/review/queue/{job_id}/assign", {
      params: { path: { job_id: pathId(form, "id") } },
      body: { take_over: flag(form, "take_over") },
    }),
  );
}
export async function decideReview(form: FormData): Promise<ActionResult> {
  const result = await settle(
    await (await api()).POST("/v1/review/queue/{job_id}/decision", {
      params: { path: { job_id: pathId(form, "id") } },
      body: { action: text(form, "action") as "approve", reason: text(form, "reason") ?? "", escalation_notes: text(form, "escalation_notes") },
    }),
  );
  if (result.ok) await go("/console");
  return result;
}
export async function createSource(form: FormData): Promise<ActionResult> {
  const kind = text(form, "kind") as "rss";
  return settle(
    await (await sourcesApi()).POST("/v1/ops/sources", {
      body: {
        slug: text(form, "slug") ?? "",
        name: text(form, "name") ?? "",
        kind,
        access_mode: text(form, "access_mode") as AccessMode,
        url: text(form, "url") ?? "",
        domain: text(form, "domain") ?? null,
        channel_handle: text(form, "channel_handle")?.replace(/^@/, "") ?? null,
      },
    }),
  );
}
export async function setPolicy(form: FormData): Promise<ActionResult> {
  return settle(
    await (await sourcesApi()).PUT("/v1/ops/sources/{source_id}/policy", {
      params: { path: { source_id: pathId(form, "id") } },
      body: {
        allowed_access_modes: list(form, "allowed_access_modes") as AccessMode[],
        robots_allowed: flag(form, "robots_allowed"),
        tos_reviewed: flag(form, "tos_reviewed"),
        redistribution: flag(form, "redistribution"),
        display_full_text: flag(form, "display_full_text"),
        requests_per_minute: int(form, "requests_per_minute") ?? 10,
      },
    }),
  );
}
export async function updateSource(form: FormData): Promise<ActionResult> {
  const status = text(form, "status");
  return settle(
    await (await sourcesApi()).PATCH("/v1/ops/sources/{source_id}", {
      params: { path: { source_id: pathId(form, "id") } },
      body: status ? { status: status as "active" | "paused" } : { name: text(form, "name"), url: text(form, "url") },
    }),
  );
}
export async function removeSource(form: FormData): Promise<ActionResult> {
  return settle(
    await (await sourcesApi()).POST("/v1/ops/sources/{source_id}/opt-out", {
      params: { path: { source_id: pathId(form, "id") } },
      body: { reason: text(form, "reason") },
    }),
  );
}
