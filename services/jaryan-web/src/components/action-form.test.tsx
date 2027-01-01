import { SwitchField } from "@resana/ui/switch";
import { toast } from "@resana/ui/toast";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Activity } from "react";
import { expect, it, vi } from "vitest";
import { renderUI } from "@/test/intl";
import { ActionButton, ActionForm, Fresh } from "./action-form";

vi.mock("@resana/ui/toast", async (load) => ({ ...(await load<object>()), toast: vi.fn() }));

it("retains an account's message opt-out after the form is refused", async () => {
  const action = vi.fn()
    .mockResolvedValueOnce({ ok: false, error: { status: 422, title: "Review settings", fields: { locale: "Invalid" } } })
    .mockResolvedValueOnce({ ok: true });
  renderUI(
    <ActionForm action={action}>
      <SwitchField name="comms_enabled" label="Messages" defaultChecked={true} />
      <input name="locale" aria-label="Language" />
      <button type="submit">Save</button>
    </ActionForm>,
  );
  const setting = screen.getByRole("switch", { name: "Messages" });
  const save = screen.getByRole("button", { name: "Save" });
  fireEvent.click(setting);
  await act(async () => fireEvent.click(save));
  expect(screen.getByText("Review settings")).toBeVisible();
  expect(setting).not.toBeChecked();
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "en" } });
  await act(async () => fireEvent.click(save));
  expect(action).toHaveBeenCalledTimes(2);
  expect(action.mock.calls.map(([form]) => (form as FormData).has("comms_enabled"))).toEqual([false, false]);
  expect(screen.queryByText("Review settings")).toBeNull();
});

it("keeps a new draft typed while saving and clears it only after its own successful submit", async () => {
  const saved: FormData[] = [];
  let finish!: () => void;
  const pending = new Promise<void>((resolve) => { finish = resolve; });
  const action = async (data: FormData) => {
    saved.push(data);
    if (saved.length === 1) await pending;
    return { ok: true as const };
  };
  render(
    <ActionForm action={action} reset>
      <textarea aria-label="Note" name="note" />
      <button type="submit">Save</button>
    </ActionForm>,
  );
  const note = screen.getByLabelText("Note");
  fireEvent.change(note, { target: { value: "First note" } });
  await act(async () => fireEvent.click(screen.getByText("Save")));
  expect(saved[0]?.get("note")).toBe("First note");
  fireEvent.change(note, { target: { value: "یادداشت دوم" } });
  await act(async () => finish());
  expect(note).toHaveValue("یادداشت دوم");
  await act(async () => fireEvent.click(screen.getByText("Save")));
  expect(saved.map((entry) => entry.get("note"))).toEqual(["First note", "یادداشت دوم"]);
  expect(saved[1]?.get("_idem")).not.toBe(saved[0]?.get("_idem"));
  expect(note).toHaveValue("");
});

it("reports validation errors on standalone actions and retains the retry key until success", async () => {
  vi.mocked(toast).mockClear();
  const action = vi.fn()
    .mockResolvedValueOnce({ ok: false, error: { status: 422, title: "Check this item", fields: { id: "Invalid" } } })
    .mockResolvedValue({ ok: true });
  renderUI(<ActionButton action={action} fields={{ id: "item" }} success="Done">Save</ActionButton>);
  const button = screen.getByRole("button", { name: "Save" });
  await act(async () => fireEvent.click(button));
  expect(toast).toHaveBeenCalledOnce();
  expect(toast).toHaveBeenCalledWith(expect.objectContaining({ tone: "danger", title: "Check this item" }));
  await act(async () => fireEvent.click(button));
  expect(toast).toHaveBeenLastCalledWith({ title: "Done", tone: "success" });
  await act(async () => fireEvent.click(button));
  const keys = action.mock.calls.map(([data]) => (data as FormData).get("_idem"));
  expect(keys).toHaveLength(3);
  expect(keys[0]).toBeTruthy();
  expect(keys[1]).toBe(keys[0]);
  expect(keys[2]).not.toBe(keys[1]);
});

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
