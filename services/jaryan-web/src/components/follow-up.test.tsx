import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { MESSAGES, renderUI } from "@/test/intl";
import { FollowUp } from "./follow-up";

afterEach(() => { vi.unstubAllGlobals(); });

it.each(["fa", "en"] as const)("keeps the person's follow-up when a proposed edit exceeds the field limit in %s", async (locale) => {
  const t = MESSAGES[locale].followUp;
  const fa = locale === "fa";
  const user = userEvent.setup();
  const revise = vi.fn(async () => Response.json({ status: "ok", proposal: "a".repeat(3001) }));
  vi.stubGlobal("fetch", revise);
  renderUI(
    <FollowUp title="Engineer" company="Studio" applied={null} contact={null} email={null} />,
    locale,
  );
  const field = screen.getByLabelText(t.text) as HTMLTextAreaElement;
  expect(field.maxLength).toBe(3000);
  const original = field.value;
  await user.click(screen.getByRole("button", { name: fa ? "بهتر کردن با هوش مصنوعی" : "Refine with AI" }));
  await user.click(screen.getByRole("button", { name: fa ? "درست کردن غلط‌ها" : "Fix mistakes" }));
  await user.click(await screen.findByRole("button", { name: fa ? "همین متن خوب است" : "Use this text" }));
  expect(field).toHaveValue(original);
  expect(await screen.findByText(fa ? /حد مجاز/ : /longer than this field/)).toBeVisible();
  expect(revise).toHaveBeenCalledTimes(1);
});
