import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Activity } from "react";
import { expect, it, vi } from "vitest";
import { ActionForm, Fresh } from "./action-form";

it("resets a successful report only once so the next reason and privacy choice stay selected", async () => {
  const submitted: FormData[] = [];
  const action = async (form: FormData) => {
    submitted.push(form);
    return { ok: true as const, data: undefined };
  };
  render(
    <ActionForm action={action} reset aria-label="Report">
      <select aria-label="Reason" name="reason">
        <option value="scam">Scam</option>
        <option value="wrong_info">Incorrect information</option>
      </select>
      <input type="checkbox" aria-label="Anonymous" name="anonymous" />
      <button type="submit">Send</button>
    </ActionForm>,
  );
  const form = screen.getByRole("form", { name: "Report" });
  const resets = vi.fn();
  form.addEventListener("reset", resets);
  const user = userEvent.setup();
  for (let attempt = 1; attempt <= 2; attempt++) {
    await user.selectOptions(screen.getByLabelText("Reason"), "wrong_info");
    await user.click(screen.getByLabelText("Anonymous"));
    await user.click(screen.getByText("Send"));
    await waitFor(() => expect(submitted).toHaveLength(attempt));
    expect(submitted.at(-1)?.get("reason")).toBe("wrong_info");
    expect(submitted.at(-1)?.get("anonymous")).toBe("on");
    expect(screen.getByLabelText("Reason")).toHaveValue("scam");
    expect(screen.getByLabelText("Anonymous")).not.toBeChecked();
    expect(resets).toHaveBeenCalledTimes(attempt);
  }
});

it("starts the form again after its page was hidden, as Next does with a page that was left", async () => {
  const page = (mode: "visible" | "hidden") => (
    <Activity mode={mode}>
      <Fresh>
        <input aria-label="title" />
      </Fresh>
    </Activity>
  );
  const { rerender } = render(page("visible"));
  await userEvent.type(screen.getByLabelText("title"), "طراح");
  expect(screen.getByLabelText("title")).toHaveValue("طراح");
  rerender(page("hidden"));
  rerender(page("visible"));
  expect(screen.getByLabelText("title")).toHaveValue("");
});

it("keeps what was typed when the API refuses it, and empties the form after a success", async () => {
  const action = vi
    .fn()
    .mockResolvedValueOnce({ ok: false, error: { title: "This address is taken", fields: { title: "taken" } } })
    .mockResolvedValueOnce({ ok: true, data: undefined });
  render(
    <ActionForm action={action}>
      <input name="title" aria-label="title" />
      <button type="submit">save</button>
    </ActionForm>,
  );
  fireEvent.change(screen.getByLabelText("title"), { target: { value: "sara" } });
  await act(async () => fireEvent.click(screen.getByText("save")));
  expect(await screen.findByText("This address is taken")).toBeInTheDocument();
  expect(screen.getByLabelText("title")).toHaveValue("sara");
  await act(async () => fireEvent.click(screen.getByText("save")));
  await waitFor(() => expect(screen.getByLabelText("title")).toHaveValue(""));
});
