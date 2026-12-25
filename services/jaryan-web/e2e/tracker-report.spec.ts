import { expect, test } from "@playwright/test";
import { newPerson, submit } from "./support";

test("each application report fits the open workspace in English and Persian", async ({ browser }) => {
  const page = await newPerson(browser, "Leila Arden", "/tracker/new");
  try {
    const job = "Product Designer";
    const version = "Portfolio" + "Review".repeat(12);
    await page.locator('input[name="title"]:visible').fill(job);
    await page.locator('input[name="company_name"]:visible').fill("Fieldstone Books");
    await page.locator('select[name="lane"]:visible').selectOption("applied");
    await submit(page, "title");
    await page.waitForURL(/\/tracker$/);
    await page.getByRole("link", { name: job, exact: true }).click();
    await page.locator('input[name="resume_version"]:visible').fill(version);
    await submit(page, "notes");
    await expect(page.getByText("کارت ذخیره شد").filter({ visible: true }).first()).toBeVisible();

    for (const [prefix, dir] of [["/en", "ltr"], ["", "rtl"]] as const) {
      await page.goto(`${prefix}/tracker?view=report`);
      await expect(page.locator("html")).toHaveAttribute("dir", dir);
      await expect(page.getByText(version, { exact: true })).toBeVisible();
      const regions = page.locator('[data-slot="table-container"]:visible');
      await expect(regions).toHaveCount(3);
      await page.evaluate(() => document.fonts.ready);
      for (const width of [1440, 1280, 1024, 768, 705, 704, 375, 320]) {
        await page.setViewportSize({ width, height: 960 });
        const message = `Report tables at ${width}px in ${dir}`;
        await expect.poll(() => regions.evaluateAll((tables) => {
          const stacked = matchMedia("(max-width: 44rem)").matches;
          return tables.filter((table) => {
            const box = table.getBoundingClientRect();
            const labels = Array.from(table.querySelectorAll('[data-slot="mobile-label"]'));
            const headers = Array.from(table.querySelectorAll('th[scope="col"]'));
            return table.scrollWidth > table.clientWidth + 1 || box.left < -1 || box.right > innerWidth + 1 ||
              headers.length !== 5 || labels.length < 5 ||
              labels.some((label) => Boolean(label.getClientRects().length) !== stacked) ||
              (!stacked && headers.some((cell) => cell.scrollWidth > cell.clientWidth + 1));
          }).map((table) => table.getAttribute("aria-label"));
        }), { message }).toEqual([]);
      }
    }
  } finally {
    await page.context().close();
  }
});
