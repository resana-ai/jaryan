import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { expect, it, vi } from "vitest";
import { ProductFigure } from "./product-figure";
import { type SceneName, scenes } from "./scenes";

// The router requires a Next request. Browser tests cover the localized URLs.
vi.mock("@/i18n/navigation", () => ({ Link: "a" }));

const show = (scene: SceneName, locale = "fa") =>
  render(
    <NextIntlClientProvider locale={locale} messages={{}} timeZone="Asia/Tehran">
      <ProductFigure panel scene={scene} />
    </NextIntlClientProvider>,
  );

it.each(Object.keys(scenes) as SceneName[])("each button of the %s scene belongs to a drawn part", (name) => {
  const { container } = show(name);
  const drawn = new Set([...container.querySelectorAll("[data-part]")].map((g) => g.getAttribute("data-part")));
  const named = scenes[name].parts.map((part) => part.id);
  expect([...drawn].filter(Boolean).sort()).toEqual([...named].sort());
  expect(screen.getAllByRole("button").length).toBeGreaterThan(1);
});

it.each(Object.keys(scenes) as SceneName[])("the pieces of the %s scene stay on the floor and out of each other", (name) => {
  const pieces = scenes[name].parts.filter((part) => part.id !== "floor").flatMap((part) => part.solids);
  const within = 0.01;
  for (const { at, size } of pieces) {
    expect(at[0] >= 0 && at[1] >= -1 && at[0] + size[0] <= 220 && at[1] + size[1] <= 200, `${name} at ${at.join()} size ${size.join()}`).toBe(true);
  }
  const clashes = pieces.flatMap((a, i) =>
    pieces
      .slice(i + 1)
      .filter((b) => [0, 1, 2].every((axis) => a.at[axis]! + a.size[axis]! > b.at[axis]! + within && b.at[axis]! + b.size[axis]! > a.at[axis]! + within))
      // a ball and a round stem only touch where their boxes overlap
      .filter((b) => !a.ball && !b.ball)
      .map((b) => `${a.at.join()} × ${b.at.join()}`),
  );
  expect(clashes).toEqual([]);
});

it.each(["fa", "en"])("keeps every destination reachable and highlights the current step (%s)", async (locale) => {
  const user = userEvent.setup();
  show("alerts", locale);
  const [first, second] = screen.getAllByRole("button");
  await user.tab();
  expect(first).toHaveFocus();
  await user.keyboard("{Enter}");
  const links = screen.getAllByRole("link");
  expect(links).toHaveLength(screen.getAllByRole("button").length);
  expect(links[0]).toHaveAttribute("href", "/jobs");
  expect(links[0]?.closest("li")).toHaveAttribute("data-active");
  first!.style.direction = locale === "fa" ? "rtl" : "ltr";
  await user.keyboard(locale === "fa" ? "{ArrowLeft}" : "{ArrowRight}");
  expect(second).toHaveFocus();
  await user.keyboard("{Shift>}{ArrowRight}{/Shift}");
  expect(second).toHaveFocus();
  await user.hover(second!);
  expect(links[1]).toHaveAttribute("href", "/alerts/new");
  expect(links[1]?.closest("li")).toHaveAttribute("data-active");
  expect(links[0]?.closest("li")).not.toHaveAttribute("data-active");
  await user.click(second!);
  await user.unhover(second!);
  expect(second).toHaveAttribute("aria-pressed", "true");
  expect(links[1]?.closest("li")).toHaveAttribute("data-active");
});
