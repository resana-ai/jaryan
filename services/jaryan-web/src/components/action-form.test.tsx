import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Activity } from "react";
import { expect, it, vi } from "vitest";
import { ActionForm, Fresh } from "./action-form";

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
