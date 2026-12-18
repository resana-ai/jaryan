import { WEB } from "./config.js";
import { formAddress, mayRead, readPage } from "./posting.js";

const say = (key) => chrome.i18n.getMessage(key);
const language = chrome.i18n.getUILanguage().startsWith("fa") ? "fa" : "en";
document.documentElement.lang = say("@@ui_locale").slice(0, 2);
document.documentElement.dir = say("@@bidi_dir");
for (const element of document.querySelectorAll("[data-text]")) element.textContent = say(element.dataset.text);

const form = document.querySelector("form");
const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
let page = { title: tab?.title ?? "", company: "", url: tab?.url ?? "" };
if (tab?.id !== undefined && mayRead(page.url)) {
  try {
    const [answer] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: readPage });
    page = { ...page, ...answer?.result };
  } catch {
    // the browser guards some pages; the tab's title and address are enough
  }
}
if (/^https?:\/\//.test(page.url)) {
  form.elements.title.value = page.title;
  form.elements.company.value = page.company;
  form.elements.url.value = page.url;
  form.hidden = false;
} else {
  document.querySelector("#nothing").hidden = false;
}
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  await chrome.tabs.create({ url: formAddress(WEB, language, Object.fromEntries(new FormData(form))) });
  window.close();
});
