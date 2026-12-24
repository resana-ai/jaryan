import "server-only";
import { cookies } from "next/headers";
import { cache } from "react";
import { getLocale } from "next-intl/server";
import { api } from "./api/client";
import type { components } from "./api/schema";
import { SESSION_COOKIE } from "./constants";
import { env } from "./env";
import { discover } from "./oidc";

export interface Meeting {
  id: string;
  status: string;
  start: string;
  end: string;
  event_type_title: string;
  host_display_name: string;
}

/** Products a card can lead to, with the addresses Core has for them. Empty while Core is away. */
export const getSiblings = cache(async () => {
  const { data } = await (await api()).GET("/v1/me/siblings");
  return new Map((data ?? []).map((sibling) => [sibling.id, sibling]));
});

/** A page of another product in the reader's language, or null when Core has no address for it. */
export async function siblingAddress(product: components["schemas"]["Sibling"]["id"], path: string) {
  const base = (await getSiblings()).get(product)?.url;
  return base ? `${base}${(await getLocale()) === "en" ? "/en" : ""}${path}` : null;
}

/**
 * The person's meetings of today and later, read from Vaght with their own sign-in: Core exchanges their token for a
 * short one that only Vaght accepts (RFC 8693). Null when Vaght or Core does not answer.
 */
export async function getMeetings(): Promise<Meeting[] | null> {
  const base = (await getSiblings()).get("vaght")?.api_url;
  const token = (await cookies()).get(SESSION_COOKIE)?.value;
  if (!base || !token) return null;
  try {
    const { token_endpoint } = await discover();
    const signal = AbortSignal.timeout(4000);
    const exchanged = await fetch(token_endpoint, {
      method: "POST",
      cache: "no-store",
      signal,
      body: new URLSearchParams({
        grant_type: "urn:ietf:params:oauth:grant-type:token-exchange",
        client_id: env().OIDC_CLIENT_ID,
        ...(env().OIDC_CLIENT_SECRET ? { client_secret: env().OIDC_CLIENT_SECRET } : {}),
        subject_token: token,
        subject_token_type: "urn:ietf:params:oauth:token-type:access_token",
        audience: "vaght",
      }),
    });
    if (!exchanged.ok) return null;
    const { access_token } = (await exchanged.json()) as { access_token: string };
    const answer = await fetch(`${base}/v1/me/bookings?limit=50`, {
      headers: { Authorization: `Bearer ${access_token}` },
      cache: "no-store",
      signal,
    });
    if (!answer.ok) return null;
    const { items } = (await answer.json()) as { items: Meeting[] };
    return items.filter((item) => item.status === "confirmed" && Date.parse(item.end) > Date.now()).sort((a, b) => a.start.localeCompare(b.start));
  } catch {
    return null;
  }
}
