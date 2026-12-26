import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { MESSAGES, renderUI } from "@/test/intl";
import { ClaimForm, ClaimSteps } from "./claim";
import { SourceForm } from "./source-form";

const actions = vi.hoisted(() => ({ claimSource: vi.fn(), verifyClaim: vi.fn(), createSource: vi.fn() }));
vi.mock("@/lib/mutations", () => actions);
beforeEach(() => {
  vi.clearAllMocks();
  actions.claimSource.mockResolvedValue({ ok: true });
});

it.each(["fa", "en"] as const)("limits %s claims to the listed methods and fixed mailbox choices", async (locale) => {
  const t = MESSAGES[locale].sources;
  const user = userEvent.setup();
  renderUI(<ClaimForm id="feed-2" domain="jobs.example.test"
    methods={["dns_txt", "email_domain"]} again={locale === "fa"} />, locale);
  const radios = screen.getAllByRole("radio");
  expect(radios).toHaveLength(2);
  expect(radios[0]).toBeChecked();
  expect(screen.queryByRole("combobox")).toBeNull();
  await user.click(radios[1]!);
  const picker = screen.getByRole("combobox", { name: t.mailbox });
  expect(screen.getAllByRole("option").map((option) => option.textContent)).toEqual([
    "admin", "administrator", "webmaster", "hostmaster", "postmaster",
  ].map((box) => box + "@jobs.example.test"));
  await user.selectOptions(picker, "hostmaster");
  expect(actions.claimSource).not.toHaveBeenCalled();
  await user.click(screen.getByRole("button", { name: t.start }));
  await waitFor(() => expect(actions.claimSource).toHaveBeenCalledOnce());
  expect(Object.fromEntries(actions.claimSource.mock.calls[0]![0])).toMatchObject({
    id: "feed-2", claim_method: "email_domain", mailbox: "hostmaster",
  });
  await user.click(radios[0]!);
  expect(screen.queryByRole("combobox")).toBeNull();
  expect(actions.verifyClaim).not.toHaveBeenCalled();
});

it("shows DNS instructions separately from the email reply input", () => {
  const t = MESSAGES.en.sources;
  const first = renderUI(<ClaimSteps id="feed-2" method="dns_txt"
    steps={{ dns_name: "jobs.example.test", dns_record: "synthetic text" }} until="Friday" />, "en");
  expect(screen.getByText(t.todo.dns_txt)).toBeVisible();
  expect(screen.getAllByRole("term").map((row) => row.textContent)).toEqual([t.steps.dns_name, t.steps.dns_record]);
  expect(screen.getByText("jobs.example.test")).toHaveAttribute("dir", "ltr");
  expect(screen.queryByRole("textbox")).toBeNull();
  first.unmount();
  renderUI(<ClaimSteps id="feed-2" method="email_domain" steps={{}} until="Friday" />, "en");
  expect(screen.getByText(t.todo.email_domain)).toBeVisible();
  const reply = screen.getByRole("textbox");
  expect(reply).toBeRequired();
  expect(reply).toHaveAttribute("autocomplete", "one-time-code");
  expect(reply).toHaveAttribute("maxlength", "64");
  expect(actions.verifyClaim).not.toHaveBeenCalled();
});

it.each([true, false])("shows supported source types for the supplied reader configuration (%s)", async (enabled) => {
  const user = userEvent.setup();
  const { container } = renderUI(<SourceForm telegram={enabled} />, "en");
  const [kind, method] = screen.getAllByRole("combobox");
  expect(kind).toHaveValue("rss");
  expect(container.querySelector('option[value="telegram"]') !== null).toBe(enabled);
  expect(container.querySelector('input[name="domain"]')).toBeVisible();
  expect(container.querySelector('input[name="channel_handle"]')).toBeNull();
  await user.selectOptions(kind!, "bale");
  expect(container.querySelector('input[name="channel_handle"]')).toBeRequired();
  expect(container.querySelector('input[name="domain"]')).toBeNull();
  expect(method).toHaveValue("partnership_feed");
  if (enabled) {
    await user.selectOptions(kind!, "telegram");
    const methods = container.querySelectorAll('select[name="access_mode"] option');
    expect(Array.from(methods).map((o) => o.getAttribute("value"))).toEqual(["mtproto_public"]);
  }
  await user.selectOptions(kind!, "atom");
  expect(container.querySelector('input[name="channel_handle"]')).toBeNull();
  expect(container.querySelector('input[name="domain"]')).toBeVisible();
  expect(actions.createSource).not.toHaveBeenCalled();
});
