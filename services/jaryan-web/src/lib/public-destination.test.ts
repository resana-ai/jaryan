import { describe, expect, it } from "vitest";
import { publicDestination } from "./public-destination";

describe("signing in from a public page", () => {
  it("preserves a directory result and legitimate repeated filters", () => {
    const params = new URLSearchParams("q=Design&page=3&level=junior&level=mid&auth=failed&mode=outline");
    expect(publicDestination("en", "/jobs", params))
      .toBe("/en/jobs?q=Design&page=3&level=junior&level=mid");
    expect(publicDestination("fa", "/jobs/item", new URLSearchParams("code=private")))
      .toBe("/jobs/item");
  });
  it.each(["/", "/docs", "/shared/private", "//outside.test", "/settings"])
    ("opens the localized workspace from %s", (from) => {
      expect(publicDestination("en", from, new URLSearchParams("q=private"))).toBe("/en/jobs");
      expect(publicDestination("fa", from, new URLSearchParams())).toBe("/jobs");
    });
  it("keeps a usable return address when a filter would exceed the cookie budget", () => {
    const long = new URLSearchParams({ q: "ز".repeat(800), page: "2" });
    expect(publicDestination("fa", "/jobs", long)).toBe("/jobs?page=2");
  });
});
