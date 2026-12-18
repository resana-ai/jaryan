/**
 * Runs inside the page the person is looking at, only after they pressed the extension's button. It reads the
 * title and, where the site publishes one, the schema.org JobPosting. It changes nothing and sends nothing.
 */
export function readPage() {
  const found = [];
  const visit = (value) => {
    if (Array.isArray(value)) value.forEach(visit);
    else if (value && typeof value === "object") {
      if ([value["@type"]].flat().includes("JobPosting")) found.push(value);
      if (value["@graph"]) visit(value["@graph"]);
    }
  };
  for (const script of document.querySelectorAll('script[type="application/ld+json"]')) {
    try {
      visit(JSON.parse(script.textContent));
    } catch {
      // broken JSON on somebody else's page
    }
  }
  const text = (value) => (typeof value === "string" ? value.trim() : "");
  const posting = found[0];
  const employer = posting?.hiringOrganization;
  return {
    title: text(posting?.title) || document.title.trim(),
    company: text(employer) || text(employer?.name),
    url: document.querySelector('link[rel="canonical"]')?.href || location.href,
  };
}

/** Sites whose terms forbid reading the page: only the tab's own title and address are used. */
const TITLE_ONLY = ["linkedin.com"];

export function mayRead(address) {
  try {
    const { protocol, hostname } = new URL(address);
    return /^https?:$/.test(protocol) && !TITLE_ONLY.some((site) => hostname === site || hostname.endsWith(`.${site}`));
  } catch {
    return false;
  }
}

/** Jaryan's own form, filled in. The person signs in there and decides; the extension holds no token. */
export function formAddress(web, language, { title, company, url }) {
  const address = new URL(language === "en" ? "/en/tracker/new" : "/tracker/new", web);
  address.searchParams.set("origin", "extension");
  if (title) address.searchParams.set("title", title.slice(0, 500));
  if (company) address.searchParams.set("company", company.slice(0, 255));
  if (/^https?:\/\//.test(url)) address.searchParams.set("url", url.slice(0, 2000));
  return address.href;
}
