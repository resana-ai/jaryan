import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";
import { renderUI } from "@/test/intl";
import { OwnFieldInput } from "./own-field";

it.each(["en", "fa"] as const)("keeps a retired choice on the original card until deliberately replaced or cleared (%s)", async (locale) => {
  const user = userEvent.setup();
  const old = locale === "en" ? "Medium" : "میانه";
  const next = locale === "en" ? "High" : "بالا";
  const field = { key: "rank", name: "Priority", kind: "choice" as const, options: [next] };
  const { container } = renderUI(
    <>
      <form>
        <OwnFieldInput field={field} value={old} />
        <label>Notes<textarea name="notes" /></label>
      </form>
      <form><OwnFieldInput field={{ ...field, name: "Another card" }} value="" /></form>
    </>,
    locale,
  );
  const editor = container.querySelector("form")!;
  const select = screen.getByLabelText("Priority");
  expect(select).toHaveValue(old);
  const option = within(select).getByRole("option", { selected: true });
  expect(option).toHaveTextContent(old);
  expect(option.textContent).not.toBe(old);
  expect(within(screen.getByLabelText("Another card")).queryByText(old, { exact: false })).toBeNull();
  await user.type(screen.getByLabelText("Notes"), "Monday");
  expect(Object.fromEntries(new FormData(editor))).toEqual({ "extra.rank": old, notes: "Monday" });
  await user.selectOptions(select, next);
  expect(new FormData(editor).get("extra.rank")).toBe(next);
  await user.selectOptions(select, "");
  expect(new FormData(editor).get("extra.rank")).toBe("");
});
