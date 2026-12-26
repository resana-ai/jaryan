import { expect, it } from "vitest";
import { flag, int, list, pathId, text } from "./form";

const form = (fields: Record<string, string | string[]>) => {
  const data = new FormData();
  for (const [name, value] of Object.entries(fields)) for (const one of [value].flat()) data.append(name, one);
  return data;
};

it("reads fields the way people type them", () => {
  const data = form({ a: "  متن ", b: " ", n: "۱۲٬۵۰۰", bad: "x", on: "on", c: ["in_app", "", "email"] });
  expect([text(data, "a"), text(data, "b"), text(data, "none")]).toEqual(["متن", undefined, undefined]);
  expect([int(data, "n"), int(data, "bad"), int(data, "b")]).toEqual([12_500, undefined, undefined]);
  expect([flag(data, "on"), flag(data, "a")]).toEqual([true, false]);
  expect(list(data, "c")).toEqual(["in_app", "email"]);
});

it("lets nothing but an identifier into a path", () => {
  expect(pathId(form({ id: "0f3a-b" }), "id")).toBe("0f3a-b");
  for (const id of ["../ops", "a/b", "", "a?b"]) expect(() => pathId(form({ id }), "id")).toThrow();
});
