import { Archive, Ban, Bell, Bookmark, CalendarDays, ChartNoAxesColumn, CircleCheck, CirclePause, CircleX, Globe, Hourglass, Inbox, KanbanSquare, LaptopMinimal, List, type LucideIcon, Search, UserRound } from "lucide-react";
import { AppLink } from "./app-link";

const ICONS: Record<string, LucideIcon> = {
  board: KanbanSquare,
  list: List,
  calendar: CalendarDays,
  reminders: Bell,
  report: ChartNoAxesColumn,
  archived: Archive,
  open: Bookmark,
  closed: CircleX,
  here: Search,
  own: Search,
  wider: Globe,
  projects: LaptopMinimal,
  all: List,
  unassigned: Inbox,
  mine: UserRound,
  pending_review: Hourglass,
  active: CircleCheck,
  paused: CirclePause,
  opted_out: Ban,
};

/** Two or more views of one page as links, so each has its own address. */
export function ViewTabs({ label, items, current }: { label: string; items: { value: string; label: string; href: string }[]; current: string }) {
  return (
    <nav aria-label={label} className="mb-5 flex flex-wrap gap-x-1 border-b border-line">
      {items.map((item) => {
        const Icon = ICONS[item.value];
        return (
          <AppLink
            key={item.value}
            href={item.href}
            aria-current={item.value === current ? "page" : undefined}
            className="-mb-px inline-flex min-h-11 min-w-0 items-center gap-1.5 border-b-2 border-transparent px-2 sm:px-3 text-sm font-medium text-muted hover:text-fg aria-[current=page]:border-fg aria-[current=page]:text-fg max-sm:aria-[current=page]:bg-surface-2"
          >
            {Icon ? <Icon aria-hidden className="size-4 shrink-0" /> : null}
            <span className="min-w-0 [overflow-wrap:anywhere]">{item.label}</span>
          </AppLink>
        );
      })}
    </nav>
  );
}
