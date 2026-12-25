import { expect, type Page, test } from "@playwright/test";
import fa from "../src/i18n/messages/fa.json" with { type: "json" };
import { faults, look, mailedClaimCode, newPerson, signedIn, submit } from "./support";

/**
 * Needs a running stack with the made-up postings of e2e/seed.py. STAFF_EMAIL and STAFF_PASSWORD belong to an account
 * that Core treats as staff (`resana-core make-staff`); without them the staff part is skipped, and says so.
 */
let person: Page;
let owner: Page;
const DESIGNER = "طراح محصول ارشد";
const stamp = Date.now().toString(36);

test.describe.configure({ mode: "serial" });
test.afterAll(async () => {
  await person?.context().close();
  await owner?.context().close();
});

const openJob = async (page: Page, title: string) => {
  await page.goto(`/jobs?q=${encodeURIComponent(title)}`);
  await page.getByRole("link", { name: title, exact: true }).first().click();
  await expect(page.getByRole("heading", { level: 1, name: title })).toBeVisible();
};

test("a visitor searches, filters and reads postings without an account", async ({ page }) => {
  await page.goto("/");
  await look(page, "fa-home");
  await page.goto("/jobs");
  await expect(page.getByRole("link", { name: DESIGNER, exact: true })).toHaveCount(1); // two sources, one posting
  await look(page, "fa-jobs");

  await page.getByRole("checkbox", { name: "دورکاری" }).first().check();
  await expect(page).toHaveURL(/remote=remote/);
  await expect(page.getByRole("link", { name: DESIGNER, exact: true })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "برنامه‌نویس پایتون", exact: true })).toBeVisible();
  await look(page, "fa-jobs-filtered");

  await page.goto(`/jobs?q=${encodeURIComponent("خلبان")}`);
  await expect(page.getByText("آگهی‌ای پیدا نشد")).toBeVisible();
  await look(page, "fa-jobs-none");

  await openJob(page, DESIGNER);
  await expect(page.getByRole("link", { name: "استخدام آوند" }).first()).toBeVisible();
  await look(page, "fa-job");
  await openJob(page, "تایپ در منزل با درآمد بالا");
  await expect(page.getByText("مراقب باشید")).toBeVisible();
  await look(page, "fa-job-warning");

  // the seed also has a posting that asks for a deposit: its score hides it, and nobody finds it
  await page.goto(`/jobs?q=${encodeURIComponent("بیعانه")}`);
  await expect(page.getByText("آگهی‌ای پیدا نشد")).toBeVisible();

  await page.goto("/sources");
  await look(page, "fa-sources");
  for (const path of ["privacy", "terms", "docs"]) {
    await page.goto(`/${path}`);
    await look(page, `fa-${path}`);
  }
  await page.goto("/jobs/00000000-0000-4000-8000-000000000000");
  await expect(page.getByText("صفحه پیدا نشد")).toBeVisible();
});

test("a person signs up, saves a posting and gets an alert going", async ({ browser }) => {
  person = await newPerson(browser, "سارا محمدی", "/saved");
  await look(person, "fa-saved-empty");
  await openJob(person, DESIGNER);
  await person.getByRole("button", { name: /^ذخیره/ }).first().click();
  await expect(person.getByRole("button", { name: /^حذف از ذخیره‌شده‌ها/ }).first()).toBeVisible();
  await person.goto("/saved");
  await expect(person.getByRole("link", { name: DESIGNER, exact: true })).toBeVisible();
  await look(person, "fa-saved");

  await person.goto(`/alerts/new?q=${encodeURIComponent("طراح")}`);
  await expect(person.locator("[aria-live=polite] p").filter({ visible: true }).nth(1)).toHaveText("۲");
  await look(person, "fa-alert-new");
  await person.locator('[name="name"]').filter({ visible: true }).fill("طراح محصول در تهران");
  await person.locator('[name="frequency"]').filter({ visible: true }).selectOption("daily");
  await person.locator('[name="daily_hour"]').filter({ visible: true }).fill("۰۹:۳۰");
  await submit(person, "daily_hour");
  await person.waitForURL(/\/alerts$/);
  await expect(person.getByText("طراح محصول در تهران").filter({ visible: true }).first()).toBeVisible();
  await expect(person.getByText(/۰۹:۳۰|۹:۳۰/).filter({ visible: true }).first()).toBeVisible();
  await look(person, "fa-alerts");
  const pause = person.getByRole("button", { name: fa.alerts.pause, exact: true });
  const resume = person.getByRole("button", { name: fa.alerts.resume, exact: true });
  await pause.click();
  await expect(resume).toBeVisible();
  await person.reload();
  await resume.click();
  await expect(pause).toBeVisible();
  await person.reload();
  await expect(pause).toBeVisible();
  await person.getByRole("link", { name: fa.alerts.edit, exact: true }).click();
  await person.locator('[name="negative_titles"]').filter({ visible: true }).fill("کارآموز، فروش");
  await submit(person, "negative_titles");
  await person.waitForURL(/\/alerts$/);
});

test("the sign-in outlives the 15-minute session", async () => {
  const session = async () => (await person.context().cookies()).find((c) => c.name === "jaryan_session")?.value;
  const first = await session();
  await person.context().clearCookies({ name: "jaryan_session" });
  await person.goto("/saved");
  await expect(person).toHaveURL(/\/saved$/);
  expect(await session()).toBeTruthy();
  expect(await session()).not.toBe(first);
});

test("a sentence becomes filters, and the search is kept under a name", async () => {
  await person.goto("/jobs");
  await person.getByRole("searchbox").first().fill("برنامه‌نویس پایتون در اصفهان، دورکاری، بالای ۴۰ میلیون");
  await person.getByRole("button", { name: "ساختن فیلتر از یک جمله" }).click();
  await expect(person).toHaveURL(/city=/);
  await expect(person).toHaveURL(/remote=remote/);
  await expect(person).toHaveURL(/pay=40000000/);
  await expect(person.getByRole("link", { name: "برنامه‌نویس پایتون", exact: true })).toBeVisible();
  await person.locator("summary", { hasText: "ذخیرهٔ این جست‌وجو" }).click();
  await person.locator('[name="name"]').filter({ visible: true }).fill("پایتون در اصفهان");
  await submit(person, "name");
  await expect(person.getByRole("list", { name: "جست‌وجوهای من" }).getByRole("link", { name: "پایتون در اصفهان" })).toBeVisible();
  await look(person, "fa-jobs-sentence");
});

test("other sites and freelance projects are searched, and a find becomes a card", async () => {
  await person.goto("/jobs/wider?q=react");
  await expect(person.getByRole("link", { name: /Senior React Developer/ })).toHaveAttribute("href", /^https:/);
  await look(person, "fa-jobs-wider");
  await person.goto("/jobs/wider?view=projects");
  await person.locator('[name="pay"]').filter({ visible: true }).fill("۱۰٬۰۰۰٬۰۰۰");
  await submit(person, "pay");
  await expect(person).toHaveURL(/pay=/);
  await expect(person.getByText("ربات گزارش فروش با پایتون").filter({ visible: true })).toBeVisible();
  await expect(person.getByText("طراحی نشان و کارت ویزیت برای یک کافه").filter({ visible: true })).toHaveCount(0); // under the budget
  await look(person, "fa-projects");
  await person.locator("li", { hasText: "ربات گزارش فروش با پایتون" }).filter({ visible: true }).getByRole("link", { name: "افزودن به پیگیری" }).click();
  await expect(person.locator('[name="title"]').filter({ visible: true })).toHaveValue("ربات گزارش فروش با پایتون");
});

test("a posting that is not for the person is left out of the news", async () => {
  await openJob(person, "گرافیست");
  await person.locator("summary", { hasText: "این آگهی را نمی‌خواهم" }).click();
  await person.locator('[name="reason"]').filter({ visible: true }).first().selectOption("place");
  await person.getByRole("button", { name: "دیگر نشانم نده" }).click();
  await expect(person.getByRole("button", { name: "برگرداندن" })).toBeVisible();
  await look(person, "fa-job-not-for-me");
  await person.getByRole("button", { name: "برگرداندن" }).click();
  await expect(person.locator("summary", { hasText: "این آگهی را نمی‌خواهم" })).toBeVisible();
});

test("a pasted posting and a spreadsheet become cards", async () => {
  await person.goto("/tracker/new");
  await person.locator('[name="text"]').filter({ visible: true }).fill("استخدام تحلیلگر کسب‌وکار\nشرکت: راهبان\nمحل کار: مشهد\nتمام وقت، دورکاری. حقوق ۴۵ تا ۶۰ میلیون تومان.\nبرای تشکیل پرونده مبلغ ۲۰۰ هزار تومان واریز کنید.");
  await submit(person, "text");
  await expect(person.locator('[name="company_name"]').filter({ visible: true })).toHaveValue("راهبان");
  await look(person, "fa-tracker-read");
  await person.locator('[name="csv"]').filter({ visible: true }).setInputFiles({
    name: "board.csv",
    mimeType: "text/csv",
    buffer: Buffer.from("عنوان,شرکت,مرحله,تاریخ درخواست\nکارشناس محتوا,نشر برگ,درخواست داده‌ام,2026-12-01\nمدیر محصول,آوند,نامعلوم,\n"),
  });
  await submit(person, "csv");
  await expect(person.getByText("۱ کارت اضافه شد").filter({ visible: true })).toBeVisible();
  await expect(person.getByText(/ردیف ۳: این مرحله را نشناختیم/).filter({ visible: true })).toBeVisible();
  await look(person, "fa-tracker-import");
  const sheet = await person.request.get("/api/export/board");
  expect(await sheet.text()).toContain("کارشناس محتوا,نشر برگ");
});

test("applications move along the board, also with the keyboard alone", async () => {
  await openJob(person, DESIGNER);
  await person.getByRole("button", { name: "درخواست داده‌ام" }).click();
  await person.getByRole("link", { name: "کارت پیگیری" }).click();
  await person.waitForURL(/\/tracker\/[0-9a-f-]{36}$/);

  await person.goto(`/tracker/new?origin=extension&title=${encodeURIComponent("پژوهشگر تجربهٔ کاربر")}&company=${encodeURIComponent("لوح")}&url=${encodeURIComponent("https://jobs.example/7")}`);
  await expect(person.locator('[name="title"]').filter({ visible: true })).toHaveValue("پژوهشگر تجربهٔ کاربر");
  await look(person, "fa-tracker-new");
  await submit(person, "title");
  await person.waitForURL(/\/tracker$/);

  const lane = (name: string) => person.getByRole("region", { name, exact: true });
  await person.getByRole("button", { name: /: پژوهشگر تجربهٔ کاربر$/ }).focus();
  await person.keyboard.press("Enter");
  await person.getByRole("menuitem", { name: "مصاحبه" }).focus();
  await person.keyboard.press("Enter");
  await expect(lane("مصاحبه").getByRole("link", { name: "پژوهشگر تجربهٔ کاربر" })).toBeVisible();
  await person.reload();
  await expect(lane("مصاحبه").getByRole("link", { name: "پژوهشگر تجربهٔ کاربر" })).toBeVisible();
  await look(person, "fa-tracker");

  await person.getByRole("link", { name: "پژوهشگر تجربهٔ کاربر" }).click();
  await person.locator('[name="contact_name"]').filter({ visible: true }).fill("نگار احمدی");
  await person.locator('[name="tags"]').filter({ visible: true }).fill("تجربهٔ کاربر، دورکار");
  await person.locator('[name="notes"]').filter({ visible: true }).fill("پیش از مصاحبه دو نمونه‌کار پرداخت را آماده کنم.");
  await submit(person, "notes");
  await expect(person.getByText("کارت ذخیره شد").filter({ visible: true }).first()).toBeVisible();
  const reminder = person.locator("form", { has: person.locator('[name="channel"]') }).filter({ visible: true });
  await reminder.locator('[name="title"]').fill("پیگیری نتیجهٔ مصاحبه");
  await reminder.locator("button[aria-haspopup]").first().click();
  await person.locator("[role=dialog] button:not([disabled])").filter({ visible: true }).filter({ hasText: /^[۰-۹]+$/ }).last().click();
  await reminder.locator('[name="scheduled_at_time"]').fill("۲۳:۴۵");
  await reminder.locator('button[type="submit"]').click();
  await expect(person.getByText("پیگیری نتیجهٔ مصاحبه").filter({ visible: true }).first()).toBeVisible();
  await look(person, "fa-tracker-card");
  await person.locator("summary", { hasText: "نوشتن پیام پیگیری" }).click();
  await expect(person.getByLabel("متن پیام")).toHaveValue(/سلام نگار احمدی/);
  await look(person, "fa-tracker-follow-up");
  await person.goto("/tracker?view=reminders");
  await expect(person.getByText("پیگیری نتیجهٔ مصاحبه").filter({ visible: true })).toBeVisible();
  await look(person, "fa-reminders");
});

test("a person arranges the board: a lane, a field, a list and a calendar", async () => {
  await person.goto("/tracker/board");
  await person.getByRole("button", { name: "افزودن ستون" }).click();
  await person.getByLabel("نام", { exact: true }).last().fill("آزمون فنی");
  await person.getByLabel("رنگ").last().selectOption("info");
  await person.getByRole("button", { name: "افزودن فیلد" }).click();
  await person.getByLabel("نام", { exact: true }).last().fill("مهلت پاسخ");
  await person.getByLabel("نوع").last().selectOption("date");
  await look(person, "fa-tracker-arrange");
  await person.getByRole("button", { name: "ذخیرهٔ تخته" }).click();
  await person.waitForURL(/\/tracker$/);
  await person.getByRole("button", { name: /: پژوهشگر تجربهٔ کاربر$/ }).focus();
  await person.keyboard.press("Enter");
  await person.getByRole("menuitem", { name: "آزمون فنی" }).focus();
  await person.keyboard.press("Enter");
  await expect(person.getByRole("region", { name: "آزمون فنی", exact: true }).getByRole("link", { name: "پژوهشگر تجربهٔ کاربر" })).toBeVisible();
  await look(person, "fa-tracker");
  await person.getByRole("link", { name: "پژوهشگر تجربهٔ کاربر" }).click();
  await person.getByLabel("روز مصاحبه").filter({ visible: true }).first().click();
  await person.getByRole("dialog").getByRole("button", { name: "امروز" }).click();
  await person.locator('[name="interview_at_time"]').filter({ visible: true }).fill("۲۳:۵۹");
  await submit(person, "notes");
  await expect(person.getByText("کارت ذخیره شد").filter({ visible: true }).first()).toBeVisible();
  await expect(person.getByText("مرحله: آزمون فنی").filter({ visible: true }).first()).toBeVisible();
  await person.goto("/tracker?view=list");
  // The editable lane name precedes the appointment on the same line.
  await expect(person.getByText(/مصاحبه: .*۲۳:۵۹/).filter({ visible: true }).first()).toBeVisible();
  await look(person, "fa-tracker-list");
  // today's interview has no practice yet, so the board says so; "not useful" stays away
  await person.goto("/tracker");
  const steps = person.getByRole("region", { name: "قدم‌های بعدی" });
  await expect(steps.getByText("برای مصاحبهٔ «پژوهشگر تجربهٔ کاربر» تمرین کنید")).toBeVisible();
  await look(person, "fa-next-steps");
  await steps.getByRole("button", { name: /لازم ندارم: پژوهشگر/ }).click();
  await person.reload();
  await expect(person.getByText("برای مصاحبهٔ «پژوهشگر تجربهٔ کاربر» تمرین کنید")).toHaveCount(0);
  await person.goto("/tracker?view=calendar");
  await expect(person.getByRole("table").getByRole("link", { name: /پژوهشگر تجربهٔ کاربر/ }).first()).toBeVisible();
  await look(person, "fa-tracker-calendar");
  await person.goto("/tracker?view=report");
  await expect(person.getByRole("table", { name: "برای هر سایت یا کانال" }).getByText("بیرون از جریان")).toBeVisible();
  await look(person, "fa-tracker-report");
});

test("a card leads to the other products, and its dates go to a calendar", async () => {
  await person.goto("/account");
  await person.getByRole("button", { name: /^اتصال: قرارهای وقت/ }).click();
  await expect(person.getByRole("button", { name: /^قطع اتصال: قرارهای وقت/ })).toBeVisible();
  await person.goto("/tracker");
  await look(person, "fa-tracker-meetings");
  await person.getByRole("link", { name: DESIGNER }).first().click();
  const title = encodeURIComponent(DESIGNER);
  // the addresses come from the live Core; only the public title or id of the posting goes along
  for (const [name, path] of [["آماده کردن رزومه", "/tailor?job="], ["تمرین مصاحبه", "/practice"], ["بررسی حقوق بازار", `/search?q=${title}`], ["پرسیدن از یک منتور", `/mentors?q=${title}`]] as const) {
    const href = await person.getByRole("link", { name: new RegExp(name) }).getAttribute("href");
    expect(href).toMatch(/^https?:\/\//);
    expect(href).toContain(path);
  }
  await expect(person.getByRole("link", { name: /بررسی پیشنهاد همکاری/ })).toHaveCount(0); // only once there is an offer
  await expect(person.getByText("سابقهٔ کارت").filter({ visible: true })).toBeVisible();
  await expect(person.getByText("از آگهی جریان").filter({ visible: true }).or(person.getByText(/^شما/).filter({ visible: true })).first()).toBeVisible();
  const calendar = await person.request.get("/api/calendar");
  expect(calendar.status()).toBe(200);
  expect(calendar.headers()["content-type"]).toContain("text/calendar");
  expect(await calendar.text()).toContain("BEGIN:VCALENDAR");
  // a calendar app has no session: the secret address alone opens the feed, until it is switched off
  await person.goto("/account");
  await person.getByRole("button", { name: "ساختن آدرس" }).click();
  const address = await person.getByLabel("آدرس خصوصی تقویم").inputValue();
  await look(person, "fa-calendar-feed");
  const feed = await fetch(address);
  expect(feed.status).toBe(200);
  expect(await feed.text()).toContain("پژوهشگر تجربهٔ کاربر");
  await person.getByRole("button", { name: "خاموش کردن" }).click();
  await person.getByRole("dialog").or(person.getByRole("alertdialog")).getByRole("button", { name: "خاموش کردن" }).click();
  await expect(person.getByRole("button", { name: "ساختن آدرس" })).toBeVisible();
  expect((await fetch(address)).status).toBe(404);
});

test("a change made in another window is not overwritten", async () => {
  await person.goto("/tracker");
  await person.getByRole("link", { name: DESIGNER }).click();
  // Wait for the editor to load the original revision before sharing its URL.
  await expect(person.locator('[name="notes"]').filter({ visible: true })).toBeVisible();
  const other = await person.context().newPage();
  await other.goto(person.url());
  await other.locator('[name="notes"]').filter({ visible: true }).fill("نسخهٔ جدید");
  await submit(other, "notes");
  await expect(other.getByText("کارت ذخیره شد").filter({ visible: true }).first()).toBeVisible();
  await other.close();
  await person.locator('[name="notes"]').filter({ visible: true }).fill("نسخهٔ قدیمی");
  await submit(person, "notes");
  await expect(person.getByText(/صفحه را دوباره باز کنید/).filter({ visible: true }).first()).toBeVisible();
  await person.reload();
  await expect(person.locator('[name="notes"]').filter({ visible: true })).toHaveValue("نسخهٔ جدید");
  await person.getByRole("button", { name: "بایگانی" }).click();
  await person.getByRole("dialog").or(person.getByRole("alertdialog")).getByRole("button", { name: "بایگانی" }).click();
  await person.waitForURL(/\/tracker$/);
  await person.goto("/tracker?view=archived");
  await expect(person.getByRole("link", { name: DESIGNER })).toBeVisible();
  await look(person, "fa-tracker-archived");
  await person.getByRole("link", { name: DESIGNER }).first().click();
  await person.getByRole("button", { name: "برگرداندن به تخته" }).click();
  await expect(person.getByText("به تخته برگشت").filter({ visible: true }).first()).toBeVisible();
});

test("the owner of a source proves it by email and takes it out", async ({ browser }) => {
  owner = await newPerson(browser, "رضا کریمی", "/sources/avand-careers");
  await look(owner, "fa-source");
  await owner.locator('[name="claim_method"][value="dns_txt"]').filter({ visible: true }).check();
  await submit(owner, "claim_method");
  await expect(owner.locator("code").filter({ visible: true }).first()).toBeVisible();
  await look(owner, "fa-source-claim");
  await owner.locator('[name="claim_method"][value="email_domain"]').filter({ visible: true }).check();
  await owner.locator('[name="mailbox"]').filter({ visible: true }).selectOption("admin");
  await submit(owner, "claim_method");
  await expect(owner.locator('[name="code"]').filter({ visible: true })).toBeVisible();
  await owner.locator('[name="code"]').filter({ visible: true }).fill(await mailedClaimCode("admin@avand.example"));
  await submit(owner, "code");
  await expect(owner.getByText("تأیید شد که مال شماست.").filter({ visible: true })).toBeVisible();
  await owner.goto("/my-sources");
  await look(owner, "fa-my-sources");
  await owner.locator("summary").filter({ visible: true }).first().click();
  await owner.locator('[name="reason"]').filter({ visible: true }).fill("آگهی‌ها را خودمان منتشر می‌کنیم.");
  await owner.locator('[name="sure"]').filter({ visible: true }).check();
  await submit(owner, "sure");
  await expect(owner.getByText(/خارج شد و/).filter({ visible: true })).toBeVisible();
  // the posting that another source also has stays; the one that came only from here is closed
  await owner.goto(`/jobs?q=${encodeURIComponent("کارشناس منابع انسانی")}`);
  await expect(owner.getByText("آگهی‌ای پیدا نشد").filter({ visible: true })).toBeVisible();
  await owner.goto(`/jobs?q=${encodeURIComponent(DESIGNER)}`);
  await expect(owner.getByRole("link", { name: DESIGNER, exact: true })).toBeVisible();
});

test("a posting is reported", async () => {
  await openJob(person, "تایپ در منزل با درآمد بالا");
  await person.locator("summary", { hasText: "گزارش مشکل" }).filter({ visible: true }).click();
  await person.locator('[name="description"]').filter({ visible: true }).fill("پیش از مصاحبه پول خواستند.");
  await submit(person, "description");
  await expect(person.getByText("گزارش شما رسید").filter({ visible: true }).first()).toBeVisible();
});

test("staff review a report and look after the sources", async ({ browser }) => {
  const { STAFF_EMAIL, STAFF_PASSWORD } = process.env;
  test.skip(!STAFF_EMAIL || !STAFF_PASSWORD, "STAFF_EMAIL and STAFF_PASSWORD are not set");
  const staff = await signedIn(browser, "staff", "/console", STAFF_EMAIL!, STAFF_PASSWORD!);
  await look(staff, "fa-review");
  await staff.getByRole("link", { name: "تایپ در منزل با درآمد بالا" }).click();
  await staff.getByRole("button", { name: "خودم بررسی می‌کنم" }).click();
  await expect(staff.locator('[name="action"][value="reject_hide"]').filter({ visible: true })).toBeVisible();
  await look(staff, "fa-review-item");
  await staff.locator('[name="action"][value="reject_hide"]').filter({ visible: true }).check();
  await staff.locator('[name="reason"]').filter({ visible: true }).fill("پیش از استخدام پول خواسته‌اند.");
  await submit(staff, "action");
  await staff.goto(`/jobs?q=${encodeURIComponent("تایپ در منزل")}`);
  await expect(staff.getByText("آگهی‌ای پیدا نشد").filter({ visible: true })).toBeVisible();
  await staff.goto("/console/sources");
  await staff.locator("summary", { hasText: "افزودن منبع" }).filter({ visible: true }).click();
  await staff.locator('[name="name"]').filter({ visible: true }).first().fill("کارجو");
  await staff.locator('[name="slug"]').filter({ visible: true }).fill(`karju-${stamp}`);
  await staff.locator('[name="url"]').filter({ visible: true }).first().fill("https://karju.example/feed.xml");
  await staff.locator('[name="domain"]').filter({ visible: true }).fill("karju.example");
  await submit(staff, "slug");
  await expect(staff.getByRole("heading", { name: "کارجو" })).toBeVisible();
  await staff.reload();
  await look(staff, "fa-manage-sources");
  await staff.context().close();
});

test("English, light and a phone", async ({ browser }) => {
  const page0 = new URL(person.url()).origin;
  const state = await person.context().storageState();
  const pages = [["home", ""], ["jobs", "jobs"], ["jobs-wider", "jobs/wider?q=react"], ["projects", "jobs/wider?view=projects"], ["tracker-new", "tracker/new"], ["saved", "saved"], ["alerts", "alerts"], ["tracker", "tracker"], ["tracker-list", "tracker?view=list"], ["tracker-calendar", "tracker?view=calendar"], ["tracker-report", "tracker?view=report"], ["tracker-arrange", "tracker/board"], ["sources", "sources"], ["account", "account"]] as const;
  const visit = async (name: string, prefix: string, options: Parameters<typeof browser.newContext>[0], theme?: string) => {
    const context = await browser.newContext({ storageState: state, timezoneId: "Asia/Tehran", viewport: { width: 1440, height: 900 }, ...options });
    if (theme) await context.addCookies([{ name: "resana_theme", value: theme, url: page0 }]);
    const page = await context.newPage();
    page.on("pageerror", (error) => faults.push(`${name}: script error ${error.message}`));
    for (const [title, path] of pages) {
      await page.goto(`${prefix}/${path}`);
      await look(page, `${name}-${title}`);
    }
    await page.goto(`${prefix}/tracker`);
    await page.getByRole("link", { name: "پژوهشگر تجربهٔ کاربر" }).first().click();
    await look(page, `${name}-tracker-card`);
    if (name !== "en") {
      await page.goto(`/jobs?q=${encodeURIComponent(DESIGNER)}`);
      await page.getByRole("link", { name: DESIGNER, exact: true }).first().click();
      await look(page, `${name}-job`);
    }
    if (name === "en") {
      await page.goto(`/en/jobs?q=${encodeURIComponent("پایتون")}`);
      await page.getByRole("link", { name: "برنامه‌نویس پایتون", exact: true }).click();
      await look(page, "en-job");
    }
    await context.close();
  };
  await visit("en", "/en", { locale: "en-GB" });
  await visit("light", "", { locale: "fa-IR", colorScheme: "light" }, "light");
  await visit("mobile", "", { locale: "fa-IR", viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
});

test("settings are kept, the data comes as a file, and everything can be erased", async () => {
  await person.goto("/account");
  await person.locator('[name="comms_quiet_hours_start"]').filter({ visible: true }).fill("۲۳:۰۰");
  await submit(person, "comms_quiet_hours_start");
  await expect(person.getByText("ذخیره شد").filter({ visible: true }).first()).toBeVisible();
  await person.reload();
  await expect(person.locator('[name="comms_quiet_hours_start"]').filter({ visible: true })).toHaveValue("۲۳:۰۰");
  await person.getByRole("button", { name: /اتصال: درخواست‌های رسانا/ }).click();
  await expect(person.getByRole("button", { name: /^قطع اتصال: درخواست‌های رسانا/ })).toBeVisible();
  await look(person, "fa-account");
  const file = await person.request.get("/api/export");
  expect(file.status()).toBe(200);
  expect(JSON.stringify(await file.json())).toContain("طراح محصول در تهران");
  await person.goto("/alerts");
  await person.getByRole("button", { name: /^حذف/ }).click();
  await person.getByRole("dialog").or(person.getByRole("alertdialog")).getByRole("button", { name: "حذف" }).click();
  await expect(person.getByText("هنوز هشداری ندارید").filter({ visible: true })).toBeVisible();
  await person.goto("/account");
  await person.getByRole("button", { name: "پاک کردن اطلاعات من" }).click();
  await person.getByRole("dialog").or(person.getByRole("alertdialog")).getByRole("button", { name: "پاک کردن اطلاعات من" }).click();
  await expect(person.getByText("اطلاعات شما پاک شد").filter({ visible: true }).first()).toBeVisible();
  await person.goto("/saved");
  await expect(person.getByText("آگهی باز ذخیره‌شده‌ای ندارید").filter({ visible: true })).toBeVisible();
});

test("no page had an accessibility violation, a script error or sideways scrolling", () => {
  expect(faults).toEqual([]);
});
