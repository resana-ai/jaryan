import { describe, expect, it } from "vitest";
import { addressOf, filtersOf, freshness, pageOf, rials, searchOf, sortOf, webUrl } from "./jobs";

describe("the address of a search", () => {
  it("becomes the filters the API knows and drops what it does not", () => {
    expect(filtersOf({ city: ["تهران", "کرج"], remote: "remote", type: ["full_time", "made-up"], pay: "۳۰٬۰۰۰٬۰۰۰", within: "7d", level: "" })).toEqual({
      location_city: ["تهران", "کرج"],
      remote_mode: ["remote"],
      employment_type: ["full_time"],
      salary_min: 300_000_000,
      posted_within: "7d",
    });
    expect(filtersOf({ within: "1y", pay: "زیاد" })).toEqual({});
  });

  it("survives the way to an alert and back", () => {
    const address = "q=%D8%B7%D8%B1%D8%A7%D8%AD&city=%D8%AA%D9%87%D8%B1%D8%A7%D9%86&remote=remote&remote=hybrid&skill=Figma&pay=30000000&within=7d";
    const search = searchOf(address);
    expect(search.q).toBe("طراح");
    expect(new URLSearchParams(addressOf("طراح", filtersOf(search) as Record<string, unknown>)).toString()).toBe(new URLSearchParams(address).toString());
  });

  it("accepts only pages and orders that exist", () => {
    expect([pageOf({}), pageOf({ page: "3" }), pageOf({ page: "-1" }), pageOf({ page: "1.5" }), pageOf({ page: "x" })]).toEqual([1, 3, 1, 1, 1]);
    expect([sortOf({ sort: "date_desc" }), sortOf({ sort: "drop table" })]).toEqual(["date_desc", undefined]);
  });
});

it("reads toman as people type it", () => {
  expect([rials("۴۰۰"), rials("4,000"), rials("0"), rials("-5"), rials(undefined)]).toEqual([4000, 40_000, undefined, undefined, undefined]);
});

it("tells new postings from old ones", () => {
  const now = Date.parse("2026-12-20T12:00:00Z");
  expect(["2026-12-20T01:00:00Z", "2026-12-16T01:00:00Z", "2026-12-01T01:00:00Z", "2026-10-01T01:00:00Z"].map((iso) => freshness(iso, now))).toEqual(["new", "week", "month", "old"]);
});

it("makes links of web addresses only", () => {
  expect([webUrl("https://a.ir"), webUrl("javascript:alert(1)"), webUrl(null)]).toEqual(["https://a.ir", undefined, undefined]);
});
