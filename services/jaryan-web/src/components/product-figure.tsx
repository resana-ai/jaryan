"use client";

import { IsoFigure, type IsoStep } from "@resana/ui/iso";
import { renderScene, VIEW } from "@resana/ui/iso/engine";
import { Archive, ArrowLeft, Bell, BellPlus, BookOpenText, Bookmark, Clock, DoorOpen, KanbanSquare, LayoutList, ListChecks, Moon, Plus, Radio, Search, ShieldCheck, SlidersHorizontal, TriangleAlert } from "lucide-react";
import { useLocale } from "next-intl";
import type { ComponentProps } from "react";
import { Link } from "@/i18n/navigation";
import { type SceneName, scenes } from "./scenes";

type Text = readonly [en: string, fa: string];
type Entry = { id: string; icon: IsoStep["icon"]; label: Text; description: Text; href: string };

const entries: Record<SceneName, readonly Entry[]> = {
  home: [
    { id: "sources", icon: Radio, label: ["Sources", "منبع‌ها"], description: ["See which job boards and channels contribute listings.", "ببینید آگهی‌ها از کدام سایت‌ها و کانال‌ها آمده‌اند."], href: "/sources" },
    { id: "search", icon: Search, label: ["Search", "جست‌وجو"], description: ["Narrow your search by location, pay and work arrangement.", "نتایج را بر اساس شهر، حقوق و شیوهٔ کار محدود کنید."], href: "/jobs" },
    { id: "jobs", icon: LayoutList, label: ["Jobs", "آگهی‌ها"], description: ["The same posting from several places is shown once.", "آگهی تکراری فقط یک بار نشان داده می‌شود."], href: "/jobs?sort=date_desc" },
    { id: "follow", icon: KanbanSquare, label: ["Applications", "درخواست‌ها"], description: ["Track interviews, reminders and offers for each application.", "مصاحبه‌ها، یادآورها و پیشنهادهای هر درخواست را پیگیری کنید."], href: "/tracker" },
  ],
  jobs: [
    { id: "filters", icon: SlidersHorizontal, label: ["Set an alert", "ساخت هشدار"], description: ["", ""], href: "/alerts/new" },
    { id: "results", icon: Bookmark, label: ["Saved jobs", "ذخیره‌شده‌ها"], description: ["", ""], href: "/saved" },
    { id: "origin", icon: Radio, label: ["Sources", "منبع‌ها"], description: ["", ""], href: "/sources" },
  ],
  saved: [
    { id: "kept", icon: Search, label: ["Search jobs", "جست‌وجوی شغل"], description: ["", ""], href: "/jobs" },
    { id: "next", icon: KanbanSquare, label: ["Tracker", "پیگیری"], description: ["", ""], href: "/tracker" },
    { id: "closed", icon: Archive, label: ["Closed ones", "بسته‌شده‌ها"], description: ["", ""], href: "/saved?status=closed" },
  ],
  alerts: [
    { id: "rule", icon: Search, label: ["Search jobs", "جست‌وجوی شغل"], description: ["", ""], href: "/jobs" },
    { id: "bell", icon: BellPlus, label: ["New alert", "هشدار جدید"], description: ["", ""], href: "/alerts/new" },
    { id: "hour", icon: Moon, label: ["Quiet hours", "چه ساعتی پیام نفرستیم؟"], description: ["", ""], href: "/account" },
    { id: "word", icon: Bookmark, label: ["Saved jobs", "ذخیره‌شده‌ها"], description: ["", ""], href: "/saved" },
  ],
  tracker: [
    { id: "lanes", icon: Plus, label: ["Add a card", "افزودن کارت"], description: ["", ""], href: "/tracker/new" },
    { id: "meeting", icon: Search, label: ["Search jobs", "جست‌وجوی شغل"], description: ["", ""], href: "/jobs" },
    { id: "offer", icon: Archive, label: ["Archive", "بایگانی"], description: ["", ""], href: "/tracker?view=archived" },
    { id: "reminder", icon: Clock, label: ["Reminders", "یادآورها"], description: ["", ""], href: "/tracker?view=reminders" },
  ],
  sources: [
    { id: "list", icon: Search, label: ["Search jobs", "جست‌وجوی شغل"], description: ["", ""], href: "/jobs" },
    { id: "owner", icon: ShieldCheck, label: ["My sources", "منبع‌های من"], description: ["", ""], href: "/my-sources" },
    { id: "leave", icon: DoorOpen, label: ["Privacy", "حریم خصوصی"], description: ["", ""], href: "/privacy" },
    { id: "proof", icon: BookOpenText, label: ["Guide", "راهنما"], description: ["", ""], href: "/docs" },
  ],
  review: [
    { id: "queue", icon: ListChecks, label: ["Waiting for me", "سپرده به من"], description: ["", ""], href: "/console?view=mine" },
    { id: "look", icon: Search, label: ["Search jobs", "جست‌وجوی شغل"], description: ["", ""], href: "/jobs" },
    { id: "decide", icon: Radio, label: ["Sources", "منبع‌ها"], description: ["", ""], href: "/console/sources" },
    { id: "report", icon: TriangleAlert, label: ["Most urgent", "فوری‌ترین‌ها"], description: ["", ""], href: "/console?urgency=critical" },
  ],
  account: [
    { id: "choices", icon: Bell, label: ["Alerts", "هشدارها"], description: ["", ""], href: "/alerts" },
    { id: "privacy", icon: ShieldCheck, label: ["Privacy", "حریم خصوصی"], description: ["", ""], href: "/privacy" },
    { id: "copy", icon: KanbanSquare, label: ["Tracker", "پیگیری"], description: ["", ""], href: "/tracker" },
  ],
};

/** The scene of a section. Its pieces answer to the pointer; its buttons lead to the pages they show. */
export function ProductFigure({ panel = false, scene = "home" }: { panel?: boolean; scene?: SceneName }) {
  const fa = useLocale() === "fa";
  const pick = (text: Text) => text[fa ? 1 : 0];
  return (
    <IsoFigure
      scene={scenes[scene]}
      size={panel ? "panel" : "hero"}
      label={fa ? "تصویر تعاملی" : "Interactive picture"}
      hint={fa ? "با کلیدهای چپ و راست بین بخش‌ها حرکت کنید. برای چرخاندن تصویر، شیفت را هم نگه دارید." : "Use the arrow keys to move between parts. Hold Shift and press Left or Right to rotate."}
      steps={entries[scene].map((entry) => ({
        ...entry,
        label: pick(entry.label),
        description: pick(entry.description),
      }))}
      renderLink={(step) => (
        <Link className="product-step" href={step.href as ComponentProps<typeof Link>["href"]}>
          <step.icon aria-hidden className="size-4" />
          {step.label}
          <ArrowLeft aria-hidden className="size-4 ltr:rotate-180" />
        </Link>
      )}
    />
  );
}

/** The same scene as a still picture. */
export function ProductScene({ className = "", scene = "home" }: { className?: string; scene?: SceneName }) {
  return <svg aria-hidden className={`iso-scene ${className}`} viewBox={`0 0 ${VIEW[0]} ${VIEW[1]}`} dangerouslySetInnerHTML={{ __html: renderScene(scenes[scene]) }} />;
}
