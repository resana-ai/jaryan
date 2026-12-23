"use client";

import { FeatureMenu } from "@/components/feature-menu";
import type { copilotContext } from "@/lib/copilot";
import { AssistantLauncher, launcherHref, useAssistantLauncher } from "./assistant-launcher";
import { AppShell, type NavSection } from "@resana/ui/app-shell";
import { Avatar } from "@resana/ui/avatar";
import { Button } from "@resana/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@resana/ui/dropdown-menu";
import { LocaleSwitcher } from "@resana/ui/locale-switcher";
import { ThemeToggle } from "@resana/ui/theme";
import {
  Bell,
  Bookmark,
  KanbanSquare,
  LogOut,
  Radio,
  Search,
  ShieldCheck,
  SquareCheckBig,
  UserRound,
} from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import type { ComponentProps, ReactNode } from "react";
import {
  CommandField,
  CommandPalette,
  copilotLabel,
} from "@/components/command-palette";
import { Link, usePathname, useRouter } from "@/i18n/navigation";

function ShellLink({ href, ...props }: Omit<ComponentProps<typeof Link>, "href"> & { href: string }) {
  return <Link href={href as ComponentProps<typeof Link>["href"]} {...props} />;
}

/** One shell for people looking for work, owners of sources and staff. */
export function Shell({
  brand,
  drawerBrand,
  userName,
  staff,
  copilot = null,
  copilotBase = null,
  children,
}: {
  brand: ReactNode;
  drawerBrand?: ReactNode;
  userName: string;
  /** Jaryan staff: the review of reported postings and the sources. */
  staff: boolean;
  /** Core's copilot when Jaryan runs with Resana Core; the command menu then also asks Resana Copilot. */
  copilot?: ReturnType<typeof copilotContext>;
  copilotBase?: string | null;
  children: ReactNode;
}) {
  const t = useTranslations("shell");
  const locale = useLocale();
  const pathname = usePathname();
  const entry = copilot ?? (copilotBase ? { url: copilotBase, signedIn: true } : null);
  const assistant = useAssistantLauncher(copilot?.org);
  const router = useRouter();
  const nav: NavSection[] = [];
  nav.push({
    title: t("find"),
    items: [
      { href: "/jobs", label: t("jobs"), icon: <Search /> },
      { href: "/sources", label: t("sources"), icon: <Radio /> },
    ],
  });
  nav.push({
    title: t("mine"),
    items: [
      { href: "/saved", label: t("saved"), icon: <Bookmark /> },
      { href: "/alerts", label: t("alerts"), icon: <Bell /> },
      { href: "/tracker", label: t("tracker"), icon: <KanbanSquare /> },
      { href: "/my-sources", label: t("mySources"), icon: <ShieldCheck /> },
      { href: "/account", label: t("account"), icon: <UserRound /> },
    ],
  });
  if (staff) {
    nav.push({
      title: t("staff"),
      items: [
        { href: "/console", label: t("review"), icon: <SquareCheckBig />, exact: true },
        { href: "/console/sources", label: t("manageSources"), icon: <Radio /> },
      ],
    });
  }
  const pages = nav.flatMap((section) => section.items.map((item) => ({ href: item.href, label: item.label })));
  return (
    <>
      <AppShell
        brand={brand}
        drawerBrand={drawerBrand}
        nav={nav}
        pathname={pathname}
        linkComponent={ShellLink}
        navLabel={t("navigation")}
        topbarStart={<CommandField locale={locale} copilot={Boolean(copilot)} product="jaryan" pathname={pathname} />}
        copilot={
          entry
            ? {
                href: launcherHref(entry, locale, pathname),
                label: copilotLabel(locale),
                onOpen: assistant.open,
              }
            : undefined
        }
        topbarEnd={
          <>
            <CommandField locale={locale} copilot={Boolean(copilot)} compact />
            <FeatureMenu />
            <LocaleSwitcher
              options={[
                { locale: "fa", href: pathname === "/" ? "/" : pathname },
                { locale: "en", href: `/en${pathname === "/" ? "" : pathname}` },
              ]}
            />
            <ThemeToggle />
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="ghost" size="icon">
                  <span className="sr-only">{t("account")}</span>
                  <span aria-hidden>
                    <Avatar name={userName} size="sm" />
                  </span>
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent collisionPadding={8} className="max-w-[min(22rem,calc(100vw-1.5rem))]">
                <DropdownMenuLabel dir="auto" className="whitespace-normal wrap-anywhere">{userName}</DropdownMenuLabel>
                <DropdownMenuSeparator />
                <form action="/api/auth/logout" method="post">
                  <DropdownMenuItem asChild>
                    <button type="submit" className="min-h-[44px] w-full">
                      <LogOut /> {t("signOut")}
                    </button>
                  </DropdownMenuItem>
                </form>
              </DropdownMenuContent>
            </DropdownMenu>
          </>
        }
      >
        {children}
      </AppShell>
      {entry ? <AssistantLauncher {...assistant} context={entry} locale={locale} pathname={pathname} /> : null}
      <CommandPalette
        url={copilot?.url ?? null}
        org={copilot?.org ?? null}
        product="jaryan"
        pathname={pathname}
        locale={locale}
        links={pages}
        onNavigate={(href) => router.push(href as Parameters<typeof router.push>[0])}
      />
    </>
  );
}
