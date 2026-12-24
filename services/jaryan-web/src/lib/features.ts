import { Bell, Bookmark, KanbanSquare, Radio, Search } from "lucide-react";

export function features(fa: boolean) {
  return [
    {
      href: "/jobs",
      Icon: Search,
      device: "radar" as const,
      label: fa ? "جست‌وجوی شغل" : "Search jobs",
      instructions: fa
        ? "عنوان، مهارت یا نام شرکت را بنویسید و با شهر، شیوهٔ کار، حقوق و تاریخ انتشار فیلتر کنید. کنار هر آگهی می‌بینید از کجا آمده و کی منتشر شده است."
        : "Write a title, a skill or a company and narrow the list by city, way of working, pay and date. Every posting shows which source it came from and when it was published.",
    },
    {
      href: "/saved",
      Icon: Bookmark,
      device: "archive" as const,
      label: fa ? "آگهی‌های ذخیره‌شده" : "Saved jobs",
      instructions: fa
        ? "آگهی را از نتیجه‌های جست‌وجو یا صفحهٔ خودش ذخیره کنید. اگر بعداً بسته شود، همین‌جا می‌بینید."
        : "Save a posting from the results or from its own page. If it closes later, you see that here.",
    },
    {
      href: "/alerts",
      Icon: Bell,
      device: "broadcast" as const,
      label: fa ? "هشدار شغلی" : "Job alerts",
      instructions: fa
        ? "یک جست‌وجو را به هشدار تبدیل کنید. پیش از ساختن می‌بینید در هفت روز گذشته چند آگهی پیدا می‌شد. در رسانا یا با ایمیل خبرتان می‌کنیم."
        : "Turn a search into an alert. Before you create it you see how many postings of the last seven days match. The news comes in Resana or by email.",
    },
    {
      href: "/tracker",
      Icon: KanbanSquare,
      device: "workflow" as const,
      label: fa ? "پیگیری درخواست‌ها" : "Application tracker",
      instructions: fa
        ? "برای هر فرصت یک کارت بسازید و آن را با کشیدن یا از منوی کارت به مرحلهٔ بعد ببرید. قرار مصاحبه، یادداشت و یادآور روی همان کارت می‌ماند."
        : "Keep a card for every opening and move it between stages, by dragging or with the card's menu. The interview time, notes and reminders stay with the card.",
    },
    {
      href: "/sources",
      Icon: Radio,
      device: "network" as const,
      label: fa ? "آگهی‌ها از کجا می‌آیند؟" : "Where jobs come from",
      instructions: fa
        ? "سایت‌ها و کانال‌هایی که جریان می‌خواند. اگر یکی مال شماست، این را ثابت کنید تا بتوانید مدیریتش کنید یا از جریان خارجش کنید."
        : "The sites and channels Jaryan reads. If one of them is yours, prove it and you can manage it or take it out.",
    },
  ] as const;
}
