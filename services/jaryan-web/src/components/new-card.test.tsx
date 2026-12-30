import { act, fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { MESSAGES, renderUI } from "@/test/intl";
import { NewCard } from "./new-card";

const actions = vi.hoisted(() => ({ readPosting: vi.fn(), createCard: vi.fn() }));
vi.mock("@/lib/mutations", () => actions);
const parsed = {
  ok: true, data: { title: "Copy editor", company: "City Press", url: null, city: "Shiraz",
    skills: ["Editing", "Proofreading"], warnings: [], only_title: false },
};
const lanes = [{ value: "saved", label: "Saved" }, { value: "sent", label: "Applied" }];

beforeEach(() => {
  vi.resetAllMocks();
  actions.readPosting.mockResolvedValue(parsed);
  actions.createCard.mockResolvedValue({ ok: true });
});

function card(locale: "en" | "fa" = "en") {
  const { container } = renderUI(<NewCard draft={{ origin: "manual" }} lanes={lanes} />, locale);
  const t = MESSAGES[locale].tracker;
  const field = (name: string) => container.querySelector<HTMLInputElement>(`[name="${name}"]`)!;
  const type = (name: string, value: string) => fireEvent.change(field(name), { target: { value } });
  const read = () => userEvent.click(screen.getByRole("button", { name: t.readGo }));
  type("text", "City Press needs a copy editor");
  return { type, field, read, t };
}

it("fills a clean draft, keeps its lane and stores nothing before the final add", async () => {
  const { type, field, read, t } = card();
  type("lane", "sent");
  await read();
  expect(await screen.findByText(t.readDone)).toBeVisible();
  expect(field("title")).toHaveValue("Copy editor");
  expect(field("company_name")).toHaveValue("City Press");
  expect(field("notes").value).toContain("Editing");
  expect(field("lane")).toHaveValue("sent");
  expect(actions.createCard).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: t.add }));
  expect(actions.createCard).toHaveBeenCalledOnce();
  expect(actions.createCard.mock.calls[0]![0].get("lane")).toBe("sent");
});

it.each(["en", "fa"] as const)("keeps edited fields until the person chooses to replace them (%s)", async (locale) => {
  const { type, field, read, t } = card(locale);
  type("title", "Local editor");
  type("external_url", "https://example.test/editor");
  type("notes", "Call on Monday");
  type("lane", "sent");
  await read();
  expect(field("title")).toHaveValue("Local editor");
  expect(field("notes")).toHaveValue("Call on Monday");
  expect(field("external_url")).toHaveValue("https://example.test/editor");
  await userEvent.click(await screen.findByRole("button", { name: t.keepEdits }));
  expect(screen.queryByRole("button", { name: t.replaceEdits })).toBeNull();
  expect(field("title")).toHaveValue("Local editor");
  expect(field("title")).toHaveFocus();
  expect(field("text")).toHaveValue("City Press needs a copy editor");
  await read();
  const replace = await screen.findByRole("button", { name: t.replaceEdits });
  replace.focus();
  await userEvent.keyboard("{Enter}");
  expect(field("title")).toHaveValue("Copy editor");
  await waitFor(() => expect(field("title")).toHaveFocus());
  expect(field("notes").value).toContain(locale === "en" ? "Editing, Proofreading" : "Editing، Proofreading");
  expect(field("external_url")).toHaveValue("");
  expect(field("lane")).toHaveValue("sent");
  expect(actions.createCard).not.toHaveBeenCalled();
});

it("preserves notes entered during a slow read and drops the suggestion when the source changes", async () => {
  const result = Promise.withResolvers<typeof parsed>();
  actions.readPosting.mockReturnValueOnce(result.promise);
  const { type, field, read, t } = card();
  await read();
  await waitFor(() => expect(actions.readPosting).toHaveBeenCalledOnce());
  type("notes", "Keep this");
  await act(async () => result.resolve(parsed));
  expect(field("notes")).toHaveValue("Keep this");
  expect(await screen.findByRole("button", { name: t.replaceEdits })).toBeVisible();
  type("text", "Different posting");
  expect(screen.queryByRole("button", { name: t.replaceEdits })).toBeNull();
  expect(field("notes")).toHaveValue("Keep this");
  expect(actions.createCard).not.toHaveBeenCalled();
});

it("ignores a late result for superseded source text, even if the card is still empty", async () => {
  const result = Promise.withResolvers<typeof parsed>();
  actions.readPosting.mockReturnValueOnce(result.promise);
  const { type, field, read, t } = card();
  await read();
  await waitFor(() => expect(actions.readPosting).toHaveBeenCalledOnce());
  type("text", "Updated opening");
  await act(async () => result.resolve(parsed));
  expect(field("title")).toHaveValue("");
  expect(field("text")).toHaveValue("Updated opening");
  expect(screen.queryByText(t.readDone)).toBeNull();
  expect(actions.createCard).not.toHaveBeenCalled();
});

it("keeps an extension draft editable without any automatic read", () => {
  renderUI(<NewCard draft={{ origin: "extension", title: "Proofreader", company: "City Press" }} lanes={lanes} />, "en");
  expect(screen.getByDisplayValue("Proofreader")).toBeVisible();
  expect(screen.getByDisplayValue("City Press")).toBeVisible();
  expect(screen.queryByText(MESSAGES.en.tracker.readGo)).toBeNull();
  expect(actions.readPosting).not.toHaveBeenCalled();
  expect(actions.createCard).not.toHaveBeenCalled();
});
