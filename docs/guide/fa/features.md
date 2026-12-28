# جریان · امکانات

[معرفی](index.md) · **امکانات** · [دستیار و عامل‌ها](agents.md) · [رابط‌ها](interfaces.md) · [راه‌اندازی](deployment.md) · [English](../en/features.md)

موقعیت‌های پشتیبانی دورکار را جست‌وجو کنید. پیش از ذخیرهٔ یک موقعیت، تاریخ، کارفرما و منبع اصلی را ببینید. یادآوری بگذارید و بعد از پاسخ کارفرما، وضعیت را روی تابلو بررسی کنید.

<p align="center"><img src="../figures/features.svg" alt="آغاز کار و راهنماها" width="496"></p>

| راهنما | پیش از شروع |
| --- | --- |
| [جست‌وجوی شغل](features.md#topic-search-jobs) | حساب لازم نیست. |
| [بررسی آگهی پیش از درخواست](features.md#topic-check-posting) | صفحهٔ آگهی را باز کنید. |
| [ذخیرهٔ آگهی](features.md#topic-save-jobs) | با حساب رسانا وارد شوید. |
| [ساخت هشدار](features.md#topic-create-alert) | وارد شوید. شاید طرح شما برای هشدار فوری سقف داشته باشد. هشدار روزانه و هفتگی سقف ندارد. |
| [پیگیری درخواست‌ها](features.md#topic-track-applications) | وارد شوید. |
| [ساخت یادآور](features.md#topic-set-reminder) | یک کارت یا بخش «یادآورها» را باز کنید. |
| [جست‌وجو در سایت‌های دیگر و پروژه‌ها](features.md#topic-other-sites) | با حساب رسانا وارد شوید. |
| [آوردن از فایل اکسل، یا گرفتن تخته](features.md#topic-bring-board) | یک فایل CSV که ردیف اولش نام ستون‌هاست. |
| [دیدن مصاحبه‌ها در تقویم خودتان](features.md#topic-calendar-feed) | وارد شوید و بخش حساب را باز کنید. |
| [آوردن مصاحبه و تمرین به تخته](features.md#topic-connect-products) | وارد شوید و بخش حساب را باز کنید. |
| [افزودن از مرورگر](features.md#topic-browser-extension) | افزونهٔ مرورگر جریان را نصب کنید. |
| [ثابت کردن اینکه سایت یا کانال مال شماست](features.md#topic-own-source) | وارد شوید و صفحهٔ آن سایت یا کانال را باز کنید. |
| [خارج کردن سایت یا کانال از جریان](features.md#topic-leave-jaryan) | فقط مالک تأییدشده می‌تواند این کار را بکند. |
| [گرفتن یا پاک کردن اطلاعات من](features.md#topic-your-data) | وارد شوید. |

![جریان](../../images/workspace.png)

جریان پیوند منبع هر آگهی را نگه می‌دارد. پیش از ذخیره یا ساخت هشدار، وضعیت و تاریخ را در منبع اصلی ببینید. دسترسی به آگهی‌ها به اتصال منبع بستگی دارد.

<a id="topic-search-jobs"></a>

## جست‌وجوی شغل

<p align="center"><img src="../figures/guide-search-jobs.svg" alt="جست‌وجوی شغل" width="496"></p>

حساب لازم نیست.

### مراحل انجام

1. «آگهی‌ها» را باز کنید، عنوان، مهارت یا شرکت را بنویسید و شهر، شیوهٔ کار، حقوق یا تاریخ را انتخاب کنید.

### نمونهٔ عملی

سام برای برنامه‌نویسی پایتون در شیراز جست‌وجو می‌کند و فقط آگهی‌های دورکاری همین هفته را می‌خواهد. یک نتیجه پیدا می‌شود.

اول محدودیت تاریخ را بردارید. پیش از گسترش محدودهٔ مکانی، تاریخ و منبع آگهی‌های اضافه را مقایسه کنید.

### بررسی نتیجه

کنار هر آگهی می‌بینید از کجا و چه روزی آمده است. اگر چیزی پیدا نشد، یکی از فیلترها را بردارید یا هشدار بسازید.

> **نکتهٔ کاربردی**
>
> اگر عنوان دقیق شغل نتیجهٔ مناسبی ندارد، اول یک مهارت ضروری را جست‌وجو کنید و بعد شهر یا شیوهٔ کار را انتخاب کنید.

### رابط‌ها و ابزارهای این کار

- [`GET /v1/jobs`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=get+%2Fv1%2Fjobs)
- [`POST /v1/jobs/search`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=post+%2Fv1%2Fjobs%2Fsearch)
- [`jaryan.search_jobs`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=tools&item=read+jaryan.search_jobs)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/search-jobs) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-check-posting"></a>

## بررسی آگهی پیش از درخواست

<p align="center"><img src="../figures/guide-check-posting.svg" alt="بررسی آگهی پیش از درخواست" width="496"></p>

صفحهٔ آگهی را باز کنید.

### مراحل انجام

1. منابع را مقایسه کنید، هشدارها را بخوانید و درخواست را از آگهی اصلی بفرستید.
2. اگر اطلاعات درست نیست، «گزارش» را بزنید و پیش از ارسال، دلیل، توضیحات و گزینهٔ ناشناس را بررسی کنید.

### نمونهٔ عملی

محل کار یک آگهی در دو منبع متفاوت است. نیکا منبع اصلی را بررسی می‌کند، دلیل گزارش را برمی‌گزیند و بدون ذکر نشانی خودش، اختلاف دو شهر را توضیح می‌دهد.

پیش از ارسال، انتخاب ناشناس بودن را بازبینی کنید. اگر گزارشی از قبل در انتظار بررسی است، تنظیم ثبت‌شده را ببینید. ارسال دوباره گزارش قبلی را جایگزین نمی‌کند.

### بررسی نتیجه

تیم جریان گزارش را بررسی می‌کند. حتی با انتخاب برچسب ناشناس، جریان برای جلوگیری از گزارش تکراری ارتباط با حساب را نگه می‌دارد. مشخصات شخصی را از توضیحات پاک کنید. گزارش در انتظار بررسی جایگزین نمی‌شود.

> **نکتهٔ کاربردی**
>
> اگر گزارش دوم پذیرفته نشد، وضعیت ناشناس بودن گزارش قبلی را ببینید. تغییر گزینهٔ ناشناس، گزارش در انتظار را جایگزین نمی‌کند.

### رابط‌ها و ابزارهای این کار

- [`GET /v1/jobs/{job_id}`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=get+%2Fv1%2Fjobs%2F%7Bjob_id%7D)
- [`POST /v1/jobs/{job_id}/reports`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=post+%2Fv1%2Fjobs%2F%7Bjob_id%7D%2Freports)
- [`jaryan.get_job`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=tools&item=read+jaryan.get_job)
- [`jaryan.report_job`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=tools&item=outward+jaryan.report_job)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/check-posting) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-save-jobs"></a>

## ذخیرهٔ آگهی

<p align="center"><img src="../figures/guide-save-jobs.svg" alt="ذخیرهٔ آگهی" width="496"></p>

با حساب رسانا وارد شوید.

### مراحل انجام

1. در نتیجه‌ها یا صفحهٔ آگهی «ذخیره» را بزنید.

### نمونهٔ عملی

مینا آگهی طراحی را برای گفت‌وگو با راهنمایش ذخیره می‌کند. تا زمان جلسهٔ بعد، آگهی در منبع اصلی بسته شده است.

در ذخیره‌شده‌ها نام شرکت و عنوان شغل را پیدا کنید. آگهی را برای مراجعهٔ بعد نگه دارید یا پس از گفت‌وگو بردارید. پیش از درخواست شغل، باز بودن آگهی را بررسی کنید.

### بررسی نتیجه

آگهی در «ذخیره‌شده‌ها» می‌ماند، حتی اگر بعداً بسته شود.

> **نکتهٔ کاربردی**
>
> اگر آگهی ذخیره‌شده دیگر درخواست نمی‌پذیرد، منبع و تاریخ آن را ببینید و آگهی تازه‌تری از همان کارفرما پیدا کنید.

### رابط‌ها و ابزارهای این کار

- [`POST /v1/me/saved`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=post+%2Fv1%2Fme%2Fsaved)
- [`GET /v1/me/saved`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Fsaved)
- [`DELETE /v1/me/saved/{job_id}`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=delete+%2Fv1%2Fme%2Fsaved%2F%7Bjob_id%7D)
- [`jaryan.save_job`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=tools&item=write+jaryan.save_job)
- [`jaryan.list_saved_jobs`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=tools&item=read+jaryan.list_saved_jobs)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/save-jobs) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-create-alert"></a>

## ساخت هشدار

<p align="center"><img src="../figures/guide-create-alert.svg" alt="ساخت هشدار" width="496"></p>

وارد شوید. شاید طرح شما برای هشدار فوری سقف داشته باشد. هشدار روزانه و هفتگی سقف ندارد.

### مراحل انجام

1. در جست‌وجو «هشدار برای این جست‌وجو» را بزنید، ببینید چند آگهی پیدا می‌شود و بگویید کی و کجا خبرتان کنیم.

### نمونهٔ عملی

کیان پیش‌نمایش اعلان شغل‌های بک‌اند را می‌بیند. چون شغل‌های نامرتبط جاوا هم آمده‌اند، پایتون را به جست‌وجو اضافه می‌کند و اعلان روزانه در رسانا را برمی‌گزیند.

پیش‌نمایش جست‌وجوی دقیق‌تر را پیش از ذخیره ببینید. در فهرست اعلان‌ها وجود پایتون، برنامهٔ روزانه و محل دریافت اعلان را بررسی کنید.

### بررسی نتیجه

پیام در رسانا یا با ایمیل می‌آید. اگر نیامد، در «حساب» ببینید پیام‌ها روشن است یا نه.

> **نکتهٔ کاربردی**
>
> اگر هشدار فوری در دسترس نیست، برای همان جست‌وجو هشدار روزانه بسازید. پیش از ذخیره تعداد نتیجه‌ها را بررسی کنید.

### رابط‌ها و ابزارهای این کار

- [`POST /v1/alerts/preview`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=post+%2Fv1%2Falerts%2Fpreview)
- [`POST /v1/alerts`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=post+%2Fv1%2Falerts)
- [`GET /v1/alerts`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=get+%2Fv1%2Falerts)
- [`jaryan.preview_alert`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=tools&item=read+jaryan.preview_alert)
- [`jaryan.list_alerts`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=tools&item=read+jaryan.list_alerts)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/create-alert) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-track-applications"></a>

## پیگیری درخواست‌ها

<p align="center"><img src="../figures/guide-track-applications.svg" alt="پیگیری درخواست‌ها" width="496"></p>

وارد شوید.

### مراحل انجام

1. در صفحهٔ آگهی «درخواست داده‌ام» را بزنید یا خودتان کارت بسازید.
2. کارت را بکشید یا از منوی آن استفاده کنید.

### نمونهٔ عملی

بعد از هماهنگی مصاحبهٔ طراحی، تارا کارت نارون را از مرحلهٔ درخواست به مصاحبه می‌برد. در زبانهٔ دیگری یادداشت تازه‌تری دربارهٔ بررسی نمونه‌کار ثبت شده است.

اگر کارت عوض شده، یادداشت تازه را بخوانید و همان نسخه را جابه‌جا کنید. با باز کردن دوبارهٔ کارت، هم مرحلهٔ مصاحبه و هم یادداشت نمونه‌کار را ببینید.

### بررسی نتیجه

اگر کارت در پنجرهٔ دیگری تغییر کرده باشد، آخرین حالتش را می‌بینید و تغییر خود را دوباره انجام می‌دهید.

> **نکتهٔ کاربردی**
>
> اگر روی گوشی نمی‌توانید کارت را بکشید، مرحله را از منوی کارت تغییر دهید. پیش از ساخت کارت دوم، ستون مقصد را ببینید.

### رابط‌ها و ابزارهای این کار

- [`GET /v1/me/tracker/{item_id}`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Ftracker%2F%7Bitem_id%7D)
- [`PATCH /v1/me/tracker/{item_id}`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=patch+%2Fv1%2Fme%2Ftracker%2F%7Bitem_id%7D)
- [`GET /v1/me/tracker/{item_id}/history`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Ftracker%2F%7Bitem_id%7D%2Fhistory)
- [`jaryan.get_application`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=tools&item=read+jaryan.get_application)
- [`jaryan.update_application`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=tools&item=write+jaryan.update_application)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/track-applications) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-set-reminder"></a>

## ساخت یادآور

<p align="center"><img src="../figures/guide-set-reminder.svg" alt="ساخت یادآور" width="496"></p>

یک کارت یا بخش «یادآورها» را باز کنید.

### مراحل انجام

1. بنویسید چه چیزی را، چه روز و ساعتی به وقت تهران و کجا یادآوری کنیم.

### نمونهٔ عملی

لیلا پنجشنبه ساعت ۱۱ صبح به وقت تهران مصاحبه دارد. ساعت مصاحبه را روی کارت می‌گذارد و برای تمرین ارائه در سه‌شنبه یادآوری جداگانه می‌خواهد.

یادآوری‌های خودکار ۲۴ ساعت و دو ساعت مانده به مصاحبه را نگه دارید. برای تمرین، موضوع جداگانه‌ای مثل «تمرین ارائه» بنویسید تا با مصاحبه اشتباه نشود.

### بررسی نتیجه

برای مصاحبه‌ای که ساعت دارد، یادآور ۲۴ ساعت و ۲ ساعت پیش از آن خودکار ساخته می‌شود.

> **نکتهٔ کاربردی**
>
> اگر یادآور مصاحبه زود یا دیر می‌رسد، ساعت تهران را روی کارت با منطقهٔ زمانی دستگاهتان مقایسه کنید.

### رابط‌ها و ابزارهای این کار

- [`PATCH /v1/me/tracker/{item_id}`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=patch+%2Fv1%2Fme%2Ftracker%2F%7Bitem_id%7D)
- [`POST /v1/me/reminders`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=post+%2Fv1%2Fme%2Freminders)
- [`GET /v1/me/reminders`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Freminders)
- [`jaryan.create_reminder`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=tools&item=write+jaryan.create_reminder)
- [`jaryan.list_reminders`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=tools&item=read+jaryan.list_reminders)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/set-reminder) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-other-sites"></a>

## جست‌وجو در سایت‌های دیگر و پروژه‌ها

<p align="center"><img src="../figures/guide-other-sites.svg" alt="جست‌وجو در سایت‌های دیگر و پروژه‌ها" width="496"></p>

با حساب رسانا وارد شوید.

### مراحل انجام

1. در «آگهی‌ها» بخش «سایت‌های دیگر» یا «پروژه‌های فریلنسری» را باز کنید و مهارت، سطح، حقوق یا بودجه را بنویسید.

### نمونهٔ عملی

آرمان در بخش پروژه‌های آزادکاری یک سفارش کوتاه تصویرسازی پیدا می‌کند. بودجه را در سایت اصلی می‌بیند و برای پروژه کارتی به تابلوی خودش اضافه می‌کند.

عنوان پروژه را در پیگیری درخواست‌ها پیدا کنید. یادداشت‌هایتان را روی همان کارت بگذارید چون نتایج جست‌وجوی بیرونی ماندگار نیستند.

### بررسی نتیجه

هر نتیجه نام سایتش را دارد و همان‌جا باز می‌شود. جریان ذخیره‌اش نمی‌کند، ولی می‌توانید آن را به تخته اضافه کنید.

> **نکتهٔ کاربردی**
>
> اگر هنگام بازگشت به تخته پروژه را نمی‌بینید، سایت اصلی را دوباره باز کنید و کارتی با پیوند پروژه بسازید.

### رابط‌ها و ابزارهای این کار

- [`GET /v1/wider-jobs`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=get+%2Fv1%2Fwider-jobs)
- [`POST /v1/me/tracker`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=post+%2Fv1%2Fme%2Ftracker)
- [`GET /v1/me/tracker`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Ftracker)
- [`jaryan.search_other_sites`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=tools&item=read+jaryan.search_other_sites)
- [`jaryan.track_application`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=tools&item=write+jaryan.track_application)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/other-sites) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-bring-board"></a>

## آوردن از فایل اکسل، یا گرفتن تخته

<p align="center"><img src="../figures/guide-bring-board.svg" alt="آوردن از فایل اکسل، یا گرفتن تخته" width="496"></p>

یک فایل CSV که ردیف اولش نام ستون‌هاست.

### مراحل انجام

1. «افزودن کارت» را باز کنید و فایل را انتخاب کنید.
2. برای گرفتن تخته، در نمای فهرست «CSV» را بزنید.

### نمونهٔ عملی

سام فایل CSV پنج درخواست شغلی را وارد می‌کند. چهار ردیف روی تابلو می‌آید و گزارش ورود فایل، خالی بودن عنوان ردیف آخر را نشان می‌دهد.

عنوان را کامل کنید و فقط ردیف اصلاح‌شده را دوباره وارد کنید. قبل از گرفتن خروجی از تابلو، در نمای فهرست پنج کارت جداگانه را ببینید.

### بررسی نتیجه

اگر ردیفی خوانده نشود، دلیلش را می‌بینید و بقیه اضافه می‌شوند.

> **نکتهٔ کاربردی**
>
> اگر چند ردیف وارد نشد، سطر عنوان را نگه دارید و فقط ردیف‌های اصلاح‌شده را دوباره وارد کنید تا کارت تکراری نسازید.

### رابط‌ها و ابزارهای این کار

- [`POST /v1/me/tracker/import`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=post+%2Fv1%2Fme%2Ftracker%2Fimport)
- [`GET /v1/me/tracker`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Ftracker)
- [`GET /v1/me/tracker.csv`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Ftracker.csv)
- [`jaryan.list_tracked_applications`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=tools&item=read+jaryan.list_tracked_applications)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/bring-board) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-calendar-feed"></a>

## دیدن مصاحبه‌ها در تقویم خودتان

<p align="center"><img src="../figures/guide-calendar-feed.svg" alt="دیدن مصاحبه‌ها در تقویم خودتان" width="496"></p>

وارد شوید و بخش حساب را باز کنید.

### مراحل انجام

1. آدرس خصوصی بسازید و آن را در برنامهٔ تقویم به عنوان تقویم اشتراکی اضافه کنید.

### نمونهٔ عملی

نیکا قبلاً نشانی خصوصی تقویمش را در یک سند مشترک گذاشته است. گزینهٔ جایگزینی نشانی را می‌زند و هشدار توقف اشتراک قبلی را می‌خواند.

پس از تأیید، اشتراک را در برنامهٔ تقویم خودش جایگزین کنید. پس از تازه‌سازی ببینید مصاحبه‌ای که زمانش را می‌دانید نمایش داده می‌شود و نشانی تازه را خصوصی نگه دارید.

### بررسی نتیجه

هر کس آدرس را داشته باشد قرارها را می‌بیند. اگر پخش شد، آدرس جدید بسازید تا قبلی دیگر کار نکند.

> **نکتهٔ کاربردی**
>
> اگر پس از تعویض نشانی خصوصی دیگر زمان مصاحبه‌ها به‌روز نمی‌شود، نشانی اشتراک تقویم را هم تغییر دهید. نشانی قبلی فوراً از کار می‌افتد.

### رابط‌ها و ابزارهای این کار

- [`GET /v1/me/calendar-feed`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Fcalendar-feed)
- [`POST /v1/me/calendar-feed`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=post+%2Fv1%2Fme%2Fcalendar-feed)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/calendar-feed) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-connect-products"></a>

## آوردن مصاحبه و تمرین به تخته

<p align="center"><img src="../figures/guide-connect-products.svg" alt="آوردن مصاحبه و تمرین به تخته" width="496"></p>

وارد شوید و بخش حساب را باز کنید.

### مراحل انجام

1. وقت، صحبت یا جویا را وصل کنید.
2. در پیگیری، قرار را با یک دکمه روی کارتش بگذارید.

### نمونهٔ عملی

کیان این هفته دو مصاحبهٔ مهندسی دارد. وقت را وصل می‌کند و با توجه به نام کارفرما و ساعت، جلسهٔ چهارشنبه را به کارت «نقشهٔ شمال» پیوند می‌دهد.

وقتی جلسه در وقت به پنجشنبه منتقل شد، زمان تازه را روی کارت «نقشهٔ شمال» بررسی کنید. کارت کارفرمای دیگر باید همان قرار قبلی را نشان دهد.

### بررسی نتیجه

اگر زمان قرار در وقت تغییر کند، زمان جدید را در پیگیری می‌بینید. تا وصل نکنید چیزی نمی‌آید.

> **نکتهٔ کاربردی**
>
> اگر مصاحبه روی کارت نیست، در حساب کاربری اتصال همان محصول را بررسی کنید و جلسه را به کارت درست پیوند دهید.

### رابط‌ها و ابزارهای این کار

- [`PUT /v1/me/integrations/{kind}`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=put+%2Fv1%2Fme%2Fintegrations%2F%7Bkind%7D)
- [`GET /v1/me/outside`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Foutside)
- [`PUT /v1/me/tracker/{item_id}/meeting`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=put+%2Fv1%2Fme%2Ftracker%2F%7Bitem_id%7D%2Fmeeting)
- [`jaryan.list_linked_events`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=tools&item=read+jaryan.list_linked_events)
- [`jaryan.link_interview`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=tools&item=write+jaryan.link_interview)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/connect-products) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-browser-extension"></a>

## افزودن از مرورگر

<p align="center"><img src="../figures/guide-browser-extension.svg" alt="افزودن از مرورگر" width="496"></p>

افزونهٔ مرورگر جریان را نصب کنید.

### مراحل انجام

1. در صفحهٔ هر آگهی دکمهٔ افزونه را بزنید، عنوان را بررسی کنید و در جریان ادامه دهید.

### نمونهٔ عملی

تارا در صفحهٔ استخدام یک ناشر، افزونه را برای فرصت ویراستاری باز می‌کند. چون عنوان صفحه نام کامل سایت را هم دارد، عنوان کارت را به «ویراستار» کوتاه می‌کند.

پیش از «افزودن کارت» نام کارفرما و نشانی منبع را بررسی کنید. پس از ذخیره، عنوان اصلاح‌شده را روی تابلو پیدا کنید.

### بررسی نتیجه

تا «افزودن کارت» را نزنید چیزی ذخیره نمی‌شود. صفحه‌های خود مرورگر را نمی‌توان اضافه کرد.

> **نکتهٔ کاربردی**
>
> اگر افزونه عنوان فهرست را برداشت، اول خود آگهی را باز کنید. پیش از ذخیرهٔ کارت، کارفرما و عنوان را بررسی کنید.

### رابط‌ها و ابزارهای این کار

- [`POST /v1/me/tracker`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=post+%2Fv1%2Fme%2Ftracker)
- [`GET /v1/me/tracker`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Ftracker)
- [`jaryan.list_tracked_applications`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=tools&item=read+jaryan.list_tracked_applications)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/browser-extension) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-own-source"></a>

## ثابت کردن اینکه سایت یا کانال مال شماست

<p align="center"><img src="../figures/guide-own-source.svg" alt="ثابت کردن اینکه سایت یا کانال مال شماست" width="496"></p>

وارد شوید و صفحهٔ آن سایت یا کانال را باز کنید.

### مراحل انجام

1. یکی از راه‌ها را انتخاب کنید: کد در کانال، رکورد DNS، فایل روی سایت یا ایمیل دامنه.

### نمونهٔ عملی

مسئول سایت استخدام یک ناشر درخواست مالکیت منبع می‌دهد و تأیید با ایمیل دامنه را انتخاب می‌کند.

دامنه و مهلت نوشته‌شده روی درخواست را ببینید. کد همان درخواست را وارد کنید و پیش از مدیریت منبع، تأیید مالکیت را در «منابع من» بررسی کنید.

### بررسی نتیجه

کد را همان‌طور که هست بگذارید و بررسی را بزنید. DNS شاید چند ساعت طول بکشد. مهلت درخواست نوشته شده است.

> **نکتهٔ کاربردی**
>
> اگر بررسی DNS ناموفق بود، نام و مقدار رکورد را با درخواست فعلی تطبیق دهید. پس از انقضای درخواست، کد تازه بگیرید.

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/own-source) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-leave-jaryan"></a>

## خارج کردن سایت یا کانال از جریان

<p align="center"><img src="../figures/guide-leave-jaryan.svg" alt="خارج کردن سایت یا کانال از جریان" width="496"></p>

فقط مالک تأییدشده می‌تواند این کار را بکند.

### مراحل انجام

1. در «منبع‌های من» دکمهٔ «خارج کردن از جریان» را بزنید و تأیید کنید.

### نمونهٔ عملی

ناشری سایت قدیمی استخدام را کنار می‌گذارد ولی کانال جداگانهٔ استخدام را نگه می‌دارد. مالک تأییدشده، سایت قدیمی را در «منابع من» پیدا می‌کند.

قبل از تأیید خروج، نشانی دقیق سایت را با کانال مقایسه کنید. آگهی‌های سایت انتخاب‌شده بسته می‌شوند و متن ذخیره‌شدهٔ آن‌ها قابل بازیابی نیست.

### بررسی نتیجه

آگهی‌های آن همان لحظه بسته و متن‌ها پاک می‌شود. این کار برگشت ندارد.

> **نکتهٔ کاربردی**
>
> اگر فقط یک آگهی اشتباه است، همان آگهی را گزارش کنید. خارج کردن منبع، همهٔ آگهی‌های آن را می‌بندد.

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/leave-jaryan) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-your-data"></a>

## گرفتن یا پاک کردن اطلاعات من

<p align="center"><img src="../figures/guide-your-data.svg" alt="گرفتن یا پاک کردن اطلاعات من" width="496"></p>

وارد شوید.

### مراحل انجام

1. در «حساب» دکمهٔ «دریافت اطلاعات من» یا «پاک کردن اطلاعات من» را بزنید.

### نمونهٔ عملی

مینا پس از پذیرفتن یک پیشنهاد می‌خواهد یادداشت‌های مصاحبه را نگه دارد. قبل از تصمیم به حذف، داده‌های جریان را دریافت می‌کند.

فایل خروجی را باز کنید و یکی از یادداشت‌های مصاحبهٔ طراحی را پیدا کنید. اگر فقط می‌خواستید نسخه‌ای داشته باشید، اطلاعات حساب را نگه دارید.

### بررسی نتیجه

پاک کردن برگشت ندارد. حساب رسانا می‌ماند.

> **نکتهٔ کاربردی**
>
> اگر سابقهٔ درخواست‌های قبلی را لازم دارید، پیش از تأیید حذف، فایل اطلاعات را دانلود و باز کنید.

### رابط‌ها و ابزارهای این کار

- [`GET /v1/me/export.json`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Fexport.json)
- [`DELETE /v1/me`](../../../services/jaryan-web/public/reference/index.html?lang=fa&product=jaryan&section=api&item=delete+%2Fv1%2Fme)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/your-data) · [همهٔ قابلیت‌ها](features.md)

[معرفی](index.md) · **امکانات** · [دستیار و عامل‌ها](agents.md) · [رابط‌ها](interfaces.md) · [راه‌اندازی](deployment.md)
