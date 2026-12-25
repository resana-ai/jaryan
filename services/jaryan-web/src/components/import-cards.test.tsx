import { fireEvent, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { importCards } from "@/lib/mutations";
import { renderUI } from "@/test/intl";
import { ImportCards } from "./import-cards";

vi.mock("@/lib/mutations", () => ({ importCards: vi.fn() }));

it("names the rows that were left out", async () => {
  vi.mocked(importCards).mockResolvedValue({ ok: true, data: { added: 2, skipped: [{ row: 4, reason: "bad-stage" }] } });
  const user = userEvent.setup();
  renderUI(<ImportCards />);
  await user.upload(screen.getByLabelText("فایل"), new File(["title\na"], "board.csv", { type: "text/csv" }));
  // jsdom calls a required file field empty although it holds the file, so a click would not send the form
  fireEvent.submit(screen.getByRole("button", { name: "افزودن کارت‌ها" }).closest("form")!);
  expect(await screen.findByText("۲ کارت اضافه شد")).toBeInTheDocument();
  expect(screen.getByText("ردیف ۴: این مرحله را نشناختیم")).toBeInTheDocument();
});
