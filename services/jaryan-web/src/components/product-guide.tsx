import { ArrowLeft, BellRing, KanbanSquare, Plus, Search } from "lucide-react";
import { Link } from "@/i18n/navigation";

export function ProductGuide({ fa }: { fa: boolean }) {
  const steps = [
    {
      Icon: Search,
      title: fa ? "جست‌وجو کنید" : "Search",
      description: fa
        ? "شهر، شیوهٔ کار، حقوق و تاریخ را انتخاب کنید. آگهی‌ای که در چند جا آمده یک بار نشان داده می‌شود، با لینک همهٔ آن‌ها."
        : "Filter by city, work arrangement, pay and date. When several sources list the same opening, you’ll see one result with links to each source.",
    },
    {
      Icon: BellRing,
      title: fa ? "جست‌وجو را به هشدار تبدیل کنید" : "Set up a job alert",
      description: fa
        ? "پیش از ساختن هشدار می‌بینید در هفتهٔ گذشته چند آگهی پیدا می‌شد. خودتان بگویید فوری، روزانه یا هفتگی خبرتان کنیم."
        : "Check how many jobs matched in the last week, then choose instant, daily or weekly alerts.",
    },
    {
      Icon: KanbanSquare,
      title: fa ? "درخواست‌ها را پیگیری کنید" : "Follow your applications",
      description: fa
        ? "از ذخیره تا پیشنهاد همکاری، هر فرصت یک کارت دارد. قرار مصاحبه و یادآور را روی همان کارت بگذارید."
        : "Keep interview dates and reminders on each job card. Move the card as your application progresses.",
    },
  ];
  return (
    <section className="product-guide" aria-labelledby="guide-title">
      <div>
        <h2 id="guide-title">{fa ? "از جست‌وجو تا پیشنهاد همکاری" : "From a search to an offer"}</h2>
        <p>
          {fa
            ? "برای جست‌وجو و دیدن آگهی حساب لازم نیست. برای ذخیره، هشدار و پیگیری با حساب رسانا وارد شوید."
            : "Searching and reading postings needs no account. Sign in with Resana to save, set alerts and follow applications."}
        </p>
        <Link href="/jobs">
          {fa ? "دیدن آگهی‌ها" : "See the jobs"}
          <ArrowLeft aria-hidden className="size-5 ltr:rotate-180" />
        </Link>
      </div>
      <div>
        {steps.map(({ Icon, title, description }, index) => (
          <details key={title} open={index === 0}>
            <summary>
              <Icon aria-hidden />
              {title}
              <Plus aria-hidden />
            </summary>
            <p>{description}</p>
          </details>
        ))}
      </div>
    </section>
  );
}
