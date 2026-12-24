import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFile } from "node:fs/promises";
import { afterEach, test } from "node:test";
import { formAddress, mayRead, readPage } from "../src/posting.js";

const page = (scripts, title = "صفحه") => {
  globalThis.document = { title, querySelectorAll: () => scripts.map((textContent) => ({ textContent })), querySelector: () => null };
  globalThis.location = { href: "https://jobs.example.ir/1?ref=a" };
};
afterEach(() => {
  delete globalThis.document;
  delete globalThis.location;
});

test("the published posting is used, also inside a graph and beside broken JSON", () => {
  page(["{oops", JSON.stringify({ "@graph": [{ "@type": "WebPage" }, { "@type": ["JobPosting"], title: " طراح ", hiringOrganization: { name: "آوند" } }] })]);
  assert.deepEqual(readPage(), { title: "طراح", company: "آوند", url: "https://jobs.example.ir/1?ref=a" });
});

test("a page without one gives its title", () => {
  page([], " حسابدار ");
  assert.deepEqual(readPage(), { title: "حسابدار", company: "", url: "https://jobs.example.ir/1?ref=a" });
});

test("some sites and all browser pages are not read", () => {
  assert.equal(mayRead("https://jobs.example.ir/1"), true);
  assert.equal(mayRead("https://www.linkedin.com/jobs/view/1"), false);
  assert.equal(mayRead("chrome://settings"), false);
  assert.equal(mayRead(""), false);
});

test("the form is opened filled in, and only web addresses are passed on", () => {
  const address = new URL(formAddress("https://jaryan.example", "en", { title: "a&b", company: "", url: "https://x.ir/1?a=1&b=2" }));
  assert.equal(address.pathname, "/en/tracker/new");
  assert.deepEqual(Object.fromEntries(address.searchParams), { origin: "extension", title: "a&b", url: "https://x.ir/1?a=1&b=2" });
  assert.equal(new URL(formAddress("https://jaryan.example", "fa", { title: "t", url: "javascript:1" })).searchParams.has("url"), false);
});

test("the build holds every file the manifest and the popup name", async () => {
  const root = new URL("../", import.meta.url);
  execFileSync(process.execPath, ["build.mjs"], { cwd: root, env: { ...process.env, JARYAN_WEB_URL: "http://localhost:3310/" } });
  const read = (name) => readFile(new URL(`dist/${name}`, root));
  const manifest = JSON.parse(await read("manifest.json"));
  await Promise.all([manifest.action.default_popup, manifest.action.default_icon, ...Object.values(manifest.icons), "popup.js", "popup.css", "posting.js"].map(read));
  assert.match(String(await read("config.js")), /"http:\/\/localhost:3310"/);
  const [fa, en] = await Promise.all(["fa", "en"].map(async (l) => JSON.parse(await read(`_locales/${l}/messages.json`))));
  assert.deepEqual(Object.keys(fa), Object.keys(en));
  for (const [, key] of String(await read("popup.html")).matchAll(/data-text="(\w+)"/g)) assert.ok(fa[key], key);
});
