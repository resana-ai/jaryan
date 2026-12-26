import { expect, it } from "vitest";
import { unfit } from "./production";

const good = { ENVIRONMENT: "production", APP_URL: "https://jaryan.example.test", OIDC_ISSUER: "https://core.example.test", API_INTERNAL_URL: "http://jaryan-api:8000", SOURCES_INTERNAL_URL: "http://jaryan-sources:8001", SESSION_SECRET: "x".repeat(40) };

it("names each setting that is not fit for production", () => {
  expect(unfit(good)).toEqual([]);
  expect(unfit({ ...good, APP_URL: "http://localhost:3330" })).toEqual(["APP_URL"]);
  expect(unfit({ ...good, SESSION_SECRET: "dev-only-session-secret-change-me-000000" })).toEqual(["SESSION_SECRET"]);
  expect(unfit({ ENVIRONMENT: "production" })).toEqual(["APP_URL", "OIDC_ISSUER", "API_INTERNAL_URL", "SOURCES_INTERNAL_URL", "SESSION_SECRET"]);
  expect(unfit({})).toEqual([]);
});
