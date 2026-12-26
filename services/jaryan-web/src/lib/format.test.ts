import { expect, it } from "vitest";
import { formatter } from "./format";

const words = { range: (a: string, b: string) => `${a}..${b}`, from: (v: string) => `>${v}`, upTo: (v: string) => `<${v}` };

it("shows monthly rials as toman", () => {
  const { pay } = formatter("fa");
  expect(pay(400_000_000, 600_000_000, words)).toBe("۴۰..۶۰ میلیون تومان");
  expect(pay(8_000_000, 25_000_000, words)).toBe("۸۰۰٬۰۰۰ تومان..۲٫۵ میلیون تومان");
  expect(pay(400_000_000, 400_000_000, words)).toBe("۴۰ میلیون تومان");
  expect(pay(400_000_000, null, words)).toBe(">۴۰ میلیون تومان");
  expect(formatter("en").pay(null, 455_000_000, words)).toBe("<45.5 million toman");
  expect(pay(null, null, words)).toBeNull();
});

it("joins a list with the comma of the language and leaves gaps out", () => {
  expect(formatter("fa").list(["آوند", null, "تهران", "تهران"])).toBe("آوند، تهران");
  expect(formatter("en").list(["Avand", undefined, "Tehran"])).toBe("Avand, Tehran");
  expect([formatter("fa").digits("09:30"), formatter("fa").date(null)]).toEqual(["۰۹:۳۰", "—"]);
});
