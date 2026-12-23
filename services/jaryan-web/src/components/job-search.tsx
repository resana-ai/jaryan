"use client";

import { Button } from "@resana/ui/button";
import { Input } from "@resana/ui/input";
import { SectionTitle } from "@resana/ui/section-title";
import { NativeSelect } from "@resana/ui/select";
import { RotateCcw, Search, SlidersHorizontal, WandSparkles } from "lucide-react";
import { useSearchParams } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { type ReactNode, useEffect, useOptimistic, useRef, useState, useTransition } from "react";
import { usePathname, useRouter } from "@/i18n/navigation";
import { formatter } from "@/lib/format";
import { FILTER_KEYS, SORTS } from "@/lib/jobs";
import { readSentence } from "@/lib/mutations";
import { useDebounced } from "./action-form";
import { FilterFields, type Suggestion } from "./filter-fields";

/**
 * The search page around its results. Everything chosen lives in the address, so a search can be reloaded,
 * shared or turned into an alert, and the server renders the list again. Results stay visible while the next load.
 */
export function JobSearch({ cities, children }: { cities: Suggestion[]; children: ReactNode }) {
  const t = useTranslations("filters");
  const address = useSearchParams().toString();
  const pathname = usePathname();
  const router = useRouter();
  const f = formatter(useLocale());
  const [pending, start] = useTransition();
  // a choice shows at once, before the server has answered; a second choice adds to it
  const [chosen, choose] = useOptimistic(address);
  const params = new URLSearchParams(chosen);
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState(params.get("q") ?? "");
  const typed = useDebounced(q, 300);
  const given = params.get("q") ?? "";
  const [seen, setSeen] = useState(given);
  const [sent, setSent] = useState(given);
  const [reading, read] = useTransition();
  const [skipped, setSkipped] = useState<string[]>([]);
  const revision = useRef(0);
  const edited = () => {
    revision.current += 1;
    setSkipped([]);
  };
  useEffect(() => () => { revision.current += 1; }, []);
  // a saved search or a removed filter changed the address from outside: the box follows it
  if (!pending && given !== seen) {
    setSeen(given);
    if (given !== sent) setQ(given);
  }
  const [round, setRound] = useState(0); // a new round forgets what was typed in the fields

  const show = (next: URLSearchParams) => {
    if (next.toString() === chosen) return;
    start(() => {
      choose(next.toString());
      setSent(next.get("q") ?? "");
      router.replace(`${pathname}${next.size ? `?${next}` : ""}` as never, { scroll: false });
    });
  };
  const change = (name: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(name, value);
    else next.delete(name);
    next.delete("page");
    show(next);
  };
  useEffect(() => {
    if ((params.get("q") ?? "") !== typed.trim()) change("q", typed.trim());
    // only the typed words drive this effect
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [typed]);

  /** The sentence in the box becomes filters that the person sees and can change. */
  const understand = () => {
    const requested = ++revision.current;
    read(async () => {
      const found = await readSentence(q);
      if (!found || revision.current !== requested) return;
      const next = new URLSearchParams(params);
      const wanted = new URLSearchParams(found.address);
      for (const key of ["page", "q", ...wanted.keys()]) next.delete(key);
      for (const [key, value] of wanted) next.append(key, value);
      setSkipped(found.skipped);
      setQ(next.get("q") ?? "");
      setRound(round + 1);
      show(next);
    });
  };
  const sentence = q.trim().split(/\s+/).length >= 3;

  const active = FILTER_KEYS.reduce((sum, key) => sum + params.getAll(key).length, 0);
  return (
    <div className="grid items-start gap-6 lg:grid-cols-[17rem_minmax(0,1fr)]">
      <div role="search" onChangeCapture={edited} className="flex flex-wrap items-center gap-2 lg:col-span-2">
        <div className="relative min-w-0 flex-[1_1_16rem]">
          <Search aria-hidden className="pointer-events-none absolute start-3.5 top-1/2 size-5 -translate-y-1/2 text-muted" />
          <Input type="search" name="q" value={q} maxLength={200} onChange={(event) => setQ(event.target.value)} placeholder={t("searchHint")} aria-label={t("search")} className="h-12 ps-11 text-base" />
        </div>
        <Button variant="outline" size="lg" className="lg:hidden" aria-expanded={open} aria-controls="filters" onClick={() => setOpen(!open)}>
          <SlidersHorizontal aria-hidden />
          {t("title")}
          {active ? <span className="tabular-nums">({f.number(active)})</span> : null}
        </Button>
        <NativeSelect aria-label={t("sort")} value={params.get("sort") ?? ""} onChange={(event) => change("sort", event.target.value)} className="h-12 min-w-44 max-sm:flex-1">
          <option value="">{t("sortValues.default")}</option>
          {SORTS.map((value) => (
            <option key={value} value={value}>
              {t(`sortValues.${value}`)}
            </option>
          ))}
        </NativeSelect>
        {sentence || skipped.length ? (
          <div className="flex w-full flex-wrap items-center gap-3 text-sm">
            {sentence ? (
              <Button variant="outline" size="sm" loading={reading} onClick={understand}>
                <WandSparkles aria-hidden /> {t("understand")}
              </Button>
            ) : null}
            <p role="status" className="text-muted">
              {skipped.length ? t("skipped", { parts: f.list(skipped.map((part) => `«${part}»`)) }) : t("understandHint")}
            </p>
          </div>
        ) : null}
      </div>
      <aside id="filters" aria-label={t("title")} onChangeCapture={edited} className={`${open ? "grid" : "hidden"} gap-5 rounded-card border border-line bg-surface p-5 lg:grid`}>
        <div className="flex min-h-9 items-center justify-between gap-2">
          <SectionTitle className="font-semibold">{t("title")}</SectionTitle>
          {active ? (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                edited();
                const next = new URLSearchParams(params);
                for (const key of [...FILTER_KEYS, "page"]) next.delete(key);
                setRound(round + 1);
                show(next);
              }}
            >
              <RotateCcw aria-hidden />
              {t("clear")}
            </Button>
          ) : null}
        </div>
        <FilterFields key={round} address={params} cities={cities} onChange={(next) => {
          edited();
          show(next);
        }} />
      </aside>
      <section aria-label={t("results")} aria-busy={pending} className={`min-w-0 transition-opacity ${pending ? "opacity-60" : ""}`}>
        {children}
      </section>
    </div>
  );
}
