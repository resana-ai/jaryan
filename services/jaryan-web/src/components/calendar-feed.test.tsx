import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { endFeed, newFeed } from "@/lib/mutations";
import { MESSAGES, renderUI } from "@/test/intl";
import { CalendarFeed } from "./calendar-feed";

vi.mock("@/lib/mutations", () => ({ newFeed: vi.fn(), endFeed: vi.fn() }));

it("asks before a new address ends the old one, and then shows it once", async () => {
  const url = "https://jaryan.example/api/calendar/abc";
  vi.mocked(newFeed).mockResolvedValue({ ok: true, data: { on: true, since: "2026-12-20T12:00:00Z", url } });
  const user = userEvent.setup();
  renderUI(<CalendarFeed on since="۲۹ آذر ۱۴۰۵" />);
  expect(screen.queryByLabelText("آدرس خصوصی تقویم")).toBeNull();
  await user.click(screen.getByRole("button", { name: "آدرس جدید" }));
  expect(newFeed).not.toHaveBeenCalled();
  await user.click(screen.getAllByRole("button", { name: "آدرس جدید" }).at(-1)!);
  await waitFor(() => expect(screen.getByLabelText("آدرس خصوصی تقویم")).toHaveValue(url));
});

it("clears a revoked address before server-rendered settings refresh", async () => {
  const url = "https://jaryan.example/api/calendar/first";
  vi.mocked(newFeed).mockResolvedValue({ ok: true, data: { on: true, since: "2026-12-20T12:00:00Z", url } });
  vi.mocked(endFeed).mockResolvedValue({ ok: true });
  const user = userEvent.setup();
  renderUI(<CalendarFeed on since="۲۹ آذر ۱۴۰۵" />);
  await user.click(screen.getByRole("button", { name: "آدرس جدید" }));
  await user.click(screen.getAllByRole("button", { name: "آدرس جدید" }).at(-1)!);
  expect(await screen.findByLabelText("آدرس خصوصی تقویم")).toHaveValue(url);
  await user.click(screen.getByRole("button", { name: "خاموش کردن" }));
  await user.keyboard("{Escape}");
  expect(endFeed).not.toHaveBeenCalled();
  expect(screen.getByLabelText("آدرس خصوصی تقویم")).toHaveValue(url);
  await user.click(screen.getByRole("button", { name: "خاموش کردن" }));
  await user.click(screen.getAllByRole("button", { name: "خاموش کردن" }).at(-1)!);
  await waitFor(() => expect(screen.queryByLabelText("آدرس خصوصی تقویم")).toBeNull());
  expect(endFeed).toHaveBeenCalledTimes(1);
});

it("hides the old link if the result of replacing it is unknown, with no automatic retry", async () => {
  const t = MESSAGES.en.feed;
  const url = "https://jaryan.example/api/calendar/two";
  vi.mocked(newFeed).mockReset()
    .mockResolvedValueOnce({ ok: true, data: { on: true, since: "2026-12-20T12:00:00Z", url } })
    .mockRejectedValueOnce(new TypeError("Connection interrupted"));
  const user = userEvent.setup();
  renderUI(<CalendarFeed on since="20 Dec 2026" />, "en");
  for (const action of ["issue", "rotate"]) {
    await user.click(screen.getByRole("button", { name: t.renew }));
    await user.click(screen.getAllByRole("button", { name: t.renew }).at(-1)!);
    if (action === "issue") expect(await screen.findByLabelText(t.address)).toHaveValue(url);
  }
  await user.keyboard("{Escape}");
  expect(await screen.findByRole("alert")).toHaveTextContent(t.calendarUnknown);
  expect(screen.queryByLabelText(t.address)).toBeNull();
  expect(newFeed).toHaveBeenCalledTimes(2);
});
