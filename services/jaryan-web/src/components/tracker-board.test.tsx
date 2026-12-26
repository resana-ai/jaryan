import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { moveCard } from "@/lib/mutations";
import type { Lane } from "@/lib/pipeline";
import { STAGES } from "@/lib/stages";
import { renderUI } from "@/test/intl";
import { type Card, TrackerBoard } from "./tracker-board";

vi.mock("@/i18n/navigation", () => ({ Link: "a" }));
vi.mock("@/lib/mutations", () => ({ moveCard: vi.fn() }));
const move = vi.mocked(moveCard);

const card = (over: Partial<Card> = {}): Card => ({
  id: "11111111-1111-4111-8111-111111111111", job_id: null, external_url: null, title: "طراح محصول", company_name: "آوند", stage: "saved", lane: null, extra: {}, applied_at: null, interview_at: null,
  next_action_at: null, notes: null, tags: [], contact_name: null, contact_email: null, contact_phone: null, resume_version: null, origin: "manual", read_only: false,
  archived_at: null, version: 4, created_at: "2026-12-01T00:00:00Z", updated_at: "2026-12-01T00:00:00Z", ...over,
});
const LANES: Lane[] = STAGES.map((stage) => ({ key: stage, name: null, tone: "neutral", stage }));
const lane = (name: string) => within(screen.getByRole("region", { name }));

beforeEach(() => move.mockReset());

async function toInterview() {
  const user = userEvent.setup();
  screen.getByRole("button", { name: /طراح محصول/ }).focus();
  await user.keyboard("{Enter}");
  const target = await screen.findByRole("menuitem", { name: "مصاحبه" });
  target.focus();
  await user.keyboard("{Enter}");
}

it("moves a card with the keyboard alone and sends the version it saw", async () => {
  move.mockResolvedValue({ ok: true });
  renderUI(<TrackerBoard lanes={LANES} cards={[card()]} />);
  await toInterview();
  await waitFor(() => expect(move).toHaveBeenCalledOnce());
  expect(Object.fromEntries(move.mock.lastCall![0])).toEqual({ id: card().id, version: "4", lane: "interview" });
});

it("puts the card back when the server refuses", async () => {
  move.mockResolvedValue({ ok: false, error: { status: 409, title: "این کارت هم‌زمان ویرایش شده است" } });
  renderUI(<TrackerBoard lanes={LANES} cards={[card()]} />);
  await toInterview();
  await waitFor(() => expect(move).toHaveBeenCalled());
  await waitFor(() => expect(lane("ذخیره‌شده").getByRole("link", { name: "طراح محصول" })).toBeInTheDocument());
});

it("does not try to move a card that is read only", async () => {
  renderUI(<TrackerBoard lanes={LANES} cards={[card({ read_only: true })]} />);
  await toInterview();
  expect(move).not.toHaveBeenCalled();
});

it("shows the person's own lanes, and an unknown lane as the first of its stage", async () => {
  const own: Lane[] = [...LANES, { key: "ab12", name: "آزمون فنی", tone: "info", stage: "interview" }];
  renderUI(
    <TrackerBoard
      lanes={own}
      cards={[card({ stage: "interview", lane: "ab12" }), card({ id: "22222222-2222-4222-8222-222222222222", title: "حسابدار", stage: "interview", lane: "gone" })]}
    />,
  );
  expect(lane("آزمون فنی").getByRole("link", { name: "طراح محصول" })).toBeInTheDocument();
  expect(lane("مصاحبه").getByRole("link", { name: "حسابدار" })).toBeInTheDocument();
});
