import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { faults, look, newPerson, submit } from "./support";

type Source = {
  id: string;
  name: { fa: string; en: string };
  state: string;
  count: number;
  fetched_at: string | null;
};

// Set CORE_SOURCE_SNAPSHOT to the source metadata from the running Core's cached
// search for "react". The file is used only for assertions, never as a response.
test("Persian and English source states match Core's cached search", async ({ browser }) => {
  const snapshot = process.env.CORE_SOURCE_SNAPSHOT;
  test.skip(!snapshot, "requires metadata from the same live Core");
  const expected = JSON.parse(readFileSync(snapshot!, "utf8")) as Source[];
  expect(expected.length).toBeGreaterThan(1);
  expect(expected.some((s) => s.name.fa !== s.name.en)).toBeTruthy();
  const page = await newPerson(browser, "کاربر آزمایشی", "/jobs/wider");
  try {
    const token = (await page.context().cookies()).find((cookie) => cookie.name === "jaryan_session");
    expect(Boolean(token)).toBeTruthy();
    for (const lang of ["fa", "en"] as const) {
      const api = await page.request.get("http://127.0.0.1:9310/v1/wider-jobs?q=react", {
        headers: { "Accept-Language": lang, Authorization: `Bearer ${token!.value}` },
        maxRedirects: 0,
      });
      expect(api.status()).toBe(200);
      const answer = await api.json();
      expect(answer.ready).toBe(true);
      expect(answer.sources).toEqual(expected.map((s) => ({ ...s, name: s.name[lang] })));
      if (lang === "en") await page.goto("/en/jobs/wider");
      await expect(page.locator('[name="live"]')).not.toBeChecked();
      await page.locator('[name="q"]').fill("react");
      await submit(page, "q");
      await expect(page).toHaveURL(/q=react/);
      const en = lang === "en";
      const detail = page.locator("details").filter({ hasText: en ? "Where did we search?" : "کجا جست‌وجو کردیم؟" }).filter({ visible: true });
      await detail.locator("summary").click();
      const rows = detail.locator("li");
      await expect(rows).toHaveCount(expected.length);
      for (const [index, source] of expected.entries()) {
        const row = rows.nth(index);
        await expect(row.locator("span").first()).toHaveText(source.name[lang]);
        const status = row.locator("span").last();
        await expect(status).not.toBeEmpty();
        if (source.state === "needs_agreement") await expect(status).toContainText(en ? "agree to this source’s terms" : "شرایط این منبع");
        if (source.state === "not_connected") await expect(status).toHaveText(en ? "not connected" : "وصل نیست");
        if (source.fetched_at) await expect(status).toContainText(en ? " · read " : " · خوانده‌شده ");
      }
      await expect(page.locator("h2 a[target='_blank']").filter({ visible: true })).toHaveCount(answer.items.length);
      await look(page, `${lang}-cached`);
      if (process.env.SHOTS) await detail.screenshot({ path: `${process.env.SHOTS}/${lang}-sources.png` });
    }
    expect(faults).toEqual([]);
  } finally {
    await page.context().close();
  }
});
