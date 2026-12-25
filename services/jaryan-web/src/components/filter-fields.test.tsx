import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { expect, it, vi } from "vitest";
import { renderUI } from "@/test/intl";
import { FilterFields } from "./filter-fields";

function Bound({ seen }: { seen: (address: string) => void }) {
  const [address, setAddress] = useState("q=طراح&page=3");
  return (
    <FilterFields
      address={new URLSearchParams(address)}
      cities={[{ value: "تهران", count: 12 }]}
      onChange={(next) => {
        seen(next.toString());
        setAddress(next.toString());
      }}
    />
  );
}

it("writes every choice to the address, keeps the words and goes back to the first page", async () => {
  const user = userEvent.setup();
  const seen = vi.fn();
  renderUI(<Bound seen={seen} />);
  const last = () => Object.fromEntries([...new Set(new URLSearchParams(seen.mock.lastCall![0]).keys())].map((key) => [key, new URLSearchParams(seen.mock.lastCall![0]).getAll(key)]));
  await user.click(screen.getByRole("button", { name: /تهران/ }));
  expect(last()).toEqual({ q: ["طراح"], city: ["تهران"] });
  await user.click(screen.getByRole("checkbox", { name: "دورکاری" }));
  await user.type(screen.getByRole("textbox", { name: "مهارت" }), "Figma{Enter}");
  expect(last()).toMatchObject({ city: ["تهران"], remote: ["remote"], skill: ["Figma"] });
  await user.click(screen.getByRole("button", { name: "حذف تهران" }));
  await user.click(screen.getByRole("checkbox", { name: "دورکاری" }));
  expect(last()).toEqual({ q: ["طراح"], skill: ["Figma"] });
});
