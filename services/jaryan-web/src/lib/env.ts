import "server-only";
import { z } from "zod";
import { unfit } from "./production";

/** Server-side configuration, validated once. Values come from the Helm ConfigMap / ExternalSecret. */

const schema = z.object({
  /** Where this server reaches jaryan-api inside the cluster or the compose network. */
  API_INTERNAL_URL: z.url().default("http://localhost:9310"),
  /** The sources service: directory, ownership claims and the staff desk for sources. */
  SOURCES_INTERNAL_URL: z.url().default("http://localhost:8001"),
  /** This app's public address (the OIDC redirect and cookie security follow it). */
  APP_URL: z.url().default("http://localhost:3310"),
  /** Resana Core's issuer: sign-in discovery and token verification. */
  OIDC_ISSUER: z.url().default("http://localhost:8080"),
  /** Issuer as the browser sees it, when it differs from the in-cluster address (local compose). */
  OIDC_PUBLIC_ISSUER: z.url().optional(),
  /** The public PKCE client this app is registered as in Core. */
  OIDC_CLIENT_ID: z.string().default("jaryan-web"),
  /** Only for a confidential client; the registered clients are public. */
  OIDC_CLIENT_SECRET: z.string().optional(),
  /** Scopes the sign-in asks Core for. Core grants the staff scopes (jaryan.ops:*) to staff alone and the core.* scopes of the client by default. */
  OIDC_SCOPES: z.string().default(
    "openid profile email offline_access jaryan.jobs:read jaryan.saved:read jaryan.saved:write jaryan.alerts:read jaryan.alerts:write jaryan.tracker:read jaryan.tracker:write jaryan.settings:read jaryan.settings:write jaryan.sources:write jaryan.ops:read jaryan.ops:write core.jobs:read core.ai:use core.agents:write core.approvals:write",
  ),
  /** "on" offers Telegram channels to staff as a source; the sources service also needs its TELEGRAM_* settings. Telegram's terms forbid collecting public channels in bulk. */
  TELEGRAM_CHANNELS: z.enum(["on", "off"]).default("off"),
  /** Signs the short-lived cookies of a login in flight; at least 32 characters, from Vault. */
  SESSION_SECRET: z.string().min(32).default("dev-only-session-secret-change-me-000000"),
});

export type Env = z.infer<typeof schema>;

let cached: Env | undefined;

export function env(): Env {
  if (!cached) {
    const wrong = unfit(process.env);
    if (wrong.length) throw new Error(`Not fit for production, set: ${wrong.join(", ")}`);
  }
  cached ??= schema.parse(process.env);
  return cached;
}
