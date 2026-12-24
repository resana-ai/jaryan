"""Writes the site's reference catalog and its list of guides from the manifest, the contract and the guides below.

uv run python scripts/build-reference.py            after a change to the API, the manifest or a guide
"""

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "services" / "jaryan-web"

# id, then in English and Persian: title, before you start, steps, result and what to do when it fails
GUIDES = [
    (
        "search-jobs",
        (
            "Search jobs",
            "No account is needed.",
            "Open Jobs, type a title, skill or company, then choose city, way of working, pay or date.",
            "Every posting names its source and its date. If nothing is found, remove a filter or set an alert.",
        ),
        (
            "جست‌وجوی شغل",
            "حساب لازم نیست.",
            "«آگهی‌ها» را باز کنید، عنوان، مهارت یا شرکت را بنویسید و شهر، شیوهٔ کار، حقوق یا تاریخ را انتخاب کنید.",
            (
                "کنار هر آگهی می‌بینید از کجا و چه روزی آمده است. اگر چیزی پیدا نشد، یکی از فیلترها"
                " را بردارید یا هشدار بسازید."
            ),
        ),
    ),
    (
        "check-posting",
        (
            "Check a posting before you apply",
            "Open the posting.",
            (
                "Compare the sources, read any warnings and open the original to apply. If details "
                "are wrong, select Report and check the reason, description and anonymity setting "
                "before sending."
            ),
            (
                "Jaryan staff review reports. The anonymous option marks the report. Jaryan keeps "
                "an account link to prevent duplicates. Remove identifying details from the "
                "description. A pending report cannot be overwritten."
            ),
        ),
        (
            "بررسی آگهی پیش از درخواست",
            "صفحهٔ آگهی را باز کنید.",
            (
                "منابع را مقایسه کنید، هشدارها را بخوانید و درخواست را از آگهی اصلی بفرستید. اگر "
                "اطلاعات درست نیست، «گزارش» را بزنید و پیش از ارسال، دلیل، توضیحات و گزینهٔ ناشناس "
                "را بررسی کنید."
            ),
            (
                "تیم جریان گزارش را بررسی می‌کند. حتی با انتخاب برچسب ناشناس، جریان برای جلوگیری از"
                " گزارش تکراری ارتباط با حساب را نگه می‌دارد. مشخصات شخصی را از توضیحات پاک کنید. "
                "گزارش در انتظار بررسی جایگزین نمی‌شود."
            ),
        ),
    ),
    (
        "save-jobs",
        (
            "Save postings for later",
            "Sign in with Resana.",
            "Press Save in the results or on a posting.",
            "Saved jobs keeps them, also after the source closes them.",
        ),
        (
            "ذخیرهٔ آگهی",
            "با حساب رسانا وارد شوید.",
            "در نتیجه‌ها یا صفحهٔ آگهی «ذخیره» را بزنید.",
            "آگهی در «ذخیره‌شده‌ها» می‌ماند، حتی اگر بعداً بسته شود.",
        ),
    ),
    (
        "create-alert",
        (
            "Set an alert",
            "Sign in. Your plan may limit instant alerts; daily and weekly ones have no limit.",
            "From a search choose “Alert for this search”, look at the count, then choose how often and where.",
            "Messages reach you in Resana or by email. If none arrive, check that they are switched on under Account.",
        ),
        (
            "ساخت هشدار",
            "وارد شوید. شاید طرح شما برای هشدار فوری سقف داشته باشد. هشدار روزانه و هفتگی سقف ندارد.",
            "در جست‌وجو «هشدار برای این جست‌وجو» را بزنید، ببینید چند آگهی پیدا می‌شود و بگویید کی و کجا خبرتان کنیم.",
            "پیام در رسانا یا با ایمیل می‌آید. اگر نیامد، در «حساب» ببینید پیام‌ها روشن است یا نه.",
        ),
    ),
    (
        "track-applications",
        (
            "Follow your applications",
            "Sign in.",
            "Press “I have applied” on a posting or add a card yourself. Drag cards, or use their menu.",
            "If somebody changed the card in another window, you see the new version and make your change again.",
        ),
        (
            "پیگیری درخواست‌ها",
            "وارد شوید.",
            "در صفحهٔ آگهی «درخواست داده‌ام» را بزنید یا خودتان کارت بسازید. کارت را بکشید یا از منوی آن استفاده کنید.",
            "اگر کارت در پنجرهٔ دیگری تغییر کرده باشد، آخرین حالتش را می‌بینید و تغییر خود را دوباره انجام می‌دهید.",
        ),
    ),
    (
        "set-reminder",
        (
            "Set a reminder",
            "Open a card, or Reminders in the tracker.",
            "Write the subject, choose a day, an hour of Tehran and where it should reach you.",
            "Interviews with a time get reminders 24 and 2 hours before by themselves.",
        ),
        (
            "ساخت یادآور",
            "یک کارت یا بخش «یادآورها» را باز کنید.",
            "بنویسید چه چیزی را، چه روز و ساعتی به وقت تهران و کجا یادآوری کنیم.",
            "برای مصاحبه‌ای که ساعت دارد، یادآور ۲۴ ساعت و ۲ ساعت پیش از آن خودکار ساخته می‌شود.",
        ),
    ),
    (
        "other-sites",
        (
            "Search other sites and freelance projects",
            "Sign in with Resana.",
            "Under Jobs open Other sites or Freelance projects and set skill, level, pay or budget.",
            "Each result names its site and opens there. Jaryan stores none of them; you can add one to your board.",
        ),
        (
            "جست‌وجو در سایت‌های دیگر و پروژه‌ها",
            "با حساب رسانا وارد شوید.",
            "در «آگهی‌ها» بخش «سایت‌های دیگر» یا «پروژه‌های فریلنسری» را باز کنید و مهارت، سطح، حقوق یا بودجه را بنویسید.",
            (
                "هر نتیجه نام سایتش را دارد و همان‌جا باز می‌شود. جریان ذخیره‌اش نمی‌کند، ولی "
                "می‌توانید آن را به تخته اضافه کنید."
            ),
        ),
    ),
    (
        "bring-board",
        (
            "Bring your spreadsheet, or take the board with you",
            "A CSV file whose first row names the columns.",
            "Open Add card and choose the file. To take the board out, use CSV in the list view.",
            "Rows that cannot be read are named with the reason; the others are added.",
        ),
        (
            "آوردن از فایل اکسل، یا گرفتن تخته",
            "یک فایل CSV که ردیف اولش نام ستون‌هاست.",
            "«افزودن کارت» را باز کنید و فایل را انتخاب کنید. برای گرفتن تخته، در نمای فهرست «CSV» را بزنید.",
            "اگر ردیفی خوانده نشود، دلیلش را می‌بینید و بقیه اضافه می‌شوند.",
        ),
    ),
    (
        "calendar-feed",
        (
            "See interviews in your own calendar",
            "Sign in and open Account.",
            "Make a private address and add it to your calendar app as a subscribed calendar.",
            "Anyone with the address sees your dates. If it got out, make a new one; the old one stops at once.",
        ),
        (
            "دیدن مصاحبه‌ها در تقویم خودتان",
            "وارد شوید و بخش حساب را باز کنید.",
            "آدرس خصوصی بسازید و آن را در برنامهٔ تقویم به عنوان تقویم اشتراکی اضافه کنید.",
            "هر کس آدرس را داشته باشد قرارها را می‌بیند. اگر پخش شد، آدرس جدید بسازید تا قبلی دیگر کار نکند.",
        ),
    ),
    (
        "connect-products",
        (
            "Bring interviews and practice to the board",
            "Sign in and open Account.",
            "Switch on Vaght, Sohbat or Jooya. In the tracker, put a meeting on its card with one press.",
            "When a meeting moves in Vaght, the tracker shows the new time. Nothing comes before you switch it on.",
        ),
        (
            "آوردن مصاحبه و تمرین به تخته",
            "وارد شوید و بخش حساب را باز کنید.",
            "وقت، صحبت یا جویا را وصل کنید. در پیگیری، قرار را با یک دکمه روی کارتش بگذارید.",
            "اگر زمان قرار در وقت تغییر کند، زمان جدید را در پیگیری می‌بینید. تا وصل نکنید چیزی نمی‌آید.",
        ),
    ),
    (
        "browser-extension",
        (
            "Add a page from your browser",
            "Install the Jaryan browser extension.",
            "On a posting anywhere on the web, press its button, check the title and continue in Jaryan.",
            "Nothing is stored until you press Add card. Pages of the browser itself cannot be added.",
        ),
        (
            "افزودن از مرورگر",
            "افزونهٔ مرورگر جریان را نصب کنید.",
            "در صفحهٔ هر آگهی دکمهٔ افزونه را بزنید، عنوان را بررسی کنید و در جریان ادامه دهید.",
            "تا «افزودن کارت» را نزنید چیزی ذخیره نمی‌شود. صفحه‌های خود مرورگر را نمی‌توان اضافه کرد.",
        ),
    ),
    (
        "own-source",
        (
            "Prove that a source is yours",
            "Sign in and open the source.",
            "Choose a code in the channel, a DNS record, a file on the site or an email to the domain.",
            "Publish the code as shown and check. DNS can take some hours; the request says until when it is valid.",
        ),
        (
            "ثابت کردن اینکه سایت یا کانال مال شماست",
            "وارد شوید و صفحهٔ آن سایت یا کانال را باز کنید.",
            "یکی از راه‌ها را انتخاب کنید: کد در کانال، رکورد DNS، فایل روی سایت یا ایمیل دامنه.",
            "کد را همان‌طور که هست بگذارید و بررسی را بزنید. DNS شاید چند ساعت طول بکشد. مهلت درخواست نوشته شده است.",
        ),
    ),
    (
        "leave-jaryan",
        (
            "Take a source out",
            "Only the verified owner can do this.",
            "Open My sources, choose “Take it out of Jaryan” and confirm.",
            "Its postings close at once and the stored texts are deleted. It cannot be undone.",
        ),
        (
            "خارج کردن سایت یا کانال از جریان",
            "فقط مالک تأییدشده می‌تواند این کار را بکند.",
            "در «منبع‌های من» دکمهٔ «خارج کردن از جریان» را بزنید و تأیید کنید.",
            "آگهی‌های آن همان لحظه بسته و متن‌ها پاک می‌شود. این کار برگشت ندارد.",
        ),
    ),
    (
        "your-data",
        (
            "Download or delete your data",
            "Sign in.",
            "Open Account and choose “Download my data” or “Delete my data”.",
            "Deletion cannot be undone. Your Resana account stays.",
        ),
        (
            "گرفتن یا پاک کردن اطلاعات من",
            "وارد شوید.",
            "در «حساب» دکمهٔ «دریافت اطلاعات من» یا «پاک کردن اطلاعات من» را بزنید.",
            "پاک کردن برگشت ندارد. حساب رسانا می‌ماند.",
        ),
    ),
]

# Core's playbooks that use Jaryan (talent_copilot.yaml)
WORKFLOWS = [
    {
        "id": "job_search",
        "agent": "resana.talent_copilot",
        "model": False,
        "guidance": True,
        "title": {"en": "Find openings and check my résumés", "fa": "پیدا کردن شغل و مرور رزومه‌ها"},
        "inputs": ["job"],
        "steps": ["jaryan.search_jobs", "vitrin.list_resumes", "jooya.list_jooya_applications"],
    },
    {
        "id": "jaryan_saved",
        "agent": "resana.talent_copilot",
        "model": False,
        "guidance": True,
        "title": {"en": "Review my saved jobs", "fa": "مرور آگهی‌های ذخیره‌شده"},
        "inputs": [],
        "steps": ["jaryan.list_saved_jobs", "jaryan.list_tracked_applications"],
    },
]


def main() -> None:
    manifest = yaml.safe_load((ROOT / "deploy/resana/product.yaml").read_text(encoding="utf-8"))
    doc = yaml.safe_load((ROOT / "specs/001-jaryan-mvp/contracts/rest-api.yaml").read_text(encoding="utf-8"))
    doc.pop("servers", None)
    meta = {key: manifest[key] for key in ("id", "name", "summary", "scopes", "events", "tools") if key in manifest}
    meta["workflows"] = WORKFLOWS
    meta["handbook"] = [{"id": key, "en": en, "fa": fa} for key, en, fa in GUIDES]
    catalog = json.dumps({"meta": meta, "doc": doc}, ensure_ascii=False, separators=(",", ":"), default=str)
    (WEB / "public/reference/catalog.js").write_text(f"window.ResanaReference({catalog});\n", encoding="utf-8")
    chapters = [{"id": key, "en": en[0], "fa": fa[0]} for key, en, fa in GUIDES]
    (WEB / "src/components/feature-chapters.ts").write_text(
        "// Written by scripts/build-reference.py. Change the guides there.\n"
        f"export const chapters = {json.dumps(chapters, ensure_ascii=False, indent=2)} as const;\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
