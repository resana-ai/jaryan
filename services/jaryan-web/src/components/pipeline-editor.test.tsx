import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { savePipeline } from "@/lib/mutations";
import type { Lane } from "@/lib/pipeline";
import { STAGES } from "@/lib/stages";
import { renderUI } from "@/test/intl";
import { PipelineEditor } from "./pipeline-editor";

vi.mock("@/i18n/navigation", () => ({ Link: "a" }));
vi.mock("@/lib/mutations", () => ({ savePipeline: vi.fn() }));
const save = vi.mocked(savePipeline);
const lanes: Lane[] = STAGES.map((stage) => ({ key: stage, name: null, tone: "neutral", stage }));

beforeEach(() => save.mockReset().mockResolvedValue({ ok: true }));

it("adds, names and moves a lane and a field, and sends the whole board with the version it saw", async () => {
  const user = userEvent.setup();
  renderUI(<PipelineEditor board={{ lanes, fields: [], version: 3 }} />);
  expect(screen.getByRole("button", { name: "حذف مصاحبه" })).toBeDisabled(); // the only lane of its stage
  await user.click(screen.getByRole("button", { name: "افزودن ستون" }));
  await user.type(screen.getAllByLabelText("نام").at(-1)!, "آزمون فنی");
  await user.click(screen.getByRole("button", { name: "بالا بردن آزمون فنی" }));
  await user.click(screen.getByRole("button", { name: "افزودن فیلد" }));
  await user.type(screen.getAllByLabelText("نام").at(-1)!, "اولویت");
  await user.selectOptions(screen.getByLabelText("نوع"), "choice");
  await user.type(screen.getByLabelText("گزینه‌ها"), "بالا، پایین،");
  await user.click(screen.getByRole("button", { name: "ذخیرهٔ تخته" }));
  await waitFor(() => expect(save).toHaveBeenCalledOnce());
  const form = save.mock.lastCall![0];
  const board = JSON.parse(String(form.get("board")));
  expect(form.get("version")).toBe("3");
  expect(board.lanes.map((lane: Lane) => lane.name ?? lane.stage)).toEqual(["saved", "applied", "interview", "offer", "rejected", "آزمون فنی", "withdrawn"]);
  expect(board.lanes[5]).toEqual({ name: "آزمون فنی", tone: "neutral", stage: "interview" });
  expect(board.fields).toEqual([{ name: "اولویت", kind: "choice", options: ["بالا", "پایین"] }]);
});

it("keeps board choices in the selected language while accepting both separators", async () => {
  const user = userEvent.setup();
  renderUI(<PipelineEditor board={{ lanes, version: 2, fields: [
    { key: "interest", name: "Interest", kind: "choice", options: ["High", "Medium"] },
  ] }} />, "en");
  const choices = screen.getByLabelText("Choices");
  expect(choices).toHaveValue("High,Medium");
  await user.type(choices, "، Low, Maybe");
  expect(choices).toHaveValue("High,Medium, Low, Maybe");
  expect(save).not.toHaveBeenCalled();
  await user.click(screen.getByRole("button", { name: "Save board" }));
  await waitFor(() => expect(save).toHaveBeenCalledOnce());
  const board = JSON.parse(String(save.mock.lastCall![0].get("board")));
  expect(board.fields[0].options).toEqual(["High", "Medium", "Low", "Maybe"]);
});
