"""What the bot says. It never claims to have done something that it did not do."""

import os
from dataclasses import dataclass
from typing import Any

MESSAGES = {
    "fa": {
        "start": (
            "سلام، به جریان خوش آمدید.\nنام شغل، مهارت یا شهر را بنویسید تا آگهی‌ها را پیدا کنم.\n"
            "مثلاً: /search پایتون در تهران حداقل ۴۰ میلیون\n/help راهنما"
        ),
        "help": (
            "راهنما\n/search و هر چه دنبالش هستید: جست‌وجوی آگهی\nهر چیز دیگری هم بنویسید، برایتان جست‌وجو می‌کنم.\n"
            "هشدارها، آگهی‌های ذخیره‌شده، پیگیری درخواست‌ها و تنظیمات در سایت است:\n{web}"
        ),
        "ask": "بنویسید دنبال چه هستید. مثلاً: /search طراح محصول در اصفهان",
        "found": "{total} آگهی برای «{query}» پیدا کردم:",
        "search": "برای «{query}» چیزی پیدا نکردم. با کلمه‌های کمتری جست‌وجو کنید.",
        "more": "همهٔ نتیجه‌ها: {link}",
        "unavailable": "الان نمی‌توانم جست‌وجو کنم. کمی بعد دوباره امتحان کنید.",
        "alert": "هشدار را هنوز نمی‌توانم در این بات بسازم. با حساب رسانا اینجا بسازید:\n{link}",
        "saved": "آگهی‌های ذخیره‌شده را هنوز نمی‌توانم در این بات نشان دهم. اینجا ببینید:\n{link}",
        "tracker": "درخواست‌هایتان را هنوز نمی‌توانم در این بات نشان دهم. اینجا ببینید:\n{link}",
        "settings": "تنظیمات را هنوز نمی‌توانم در این بات عوض کنم. اینجا عوض کنید:\n{link}",
        "remote": "دورکاری",
        "toman": "{amount} میلیون تومان",
        "range": "{low} تا {high}",
    },
    "en": {
        "start": (
            "Hello, welcome to Jaryan.\nSend a job, a skill or a city and I will look for openings.\n"
            "For example: /search python in Tehran minimum 40 million\n/help Help"
        ),
        "help": (
            "Help\n/search and words: look for jobs\nAny other message is a search too.\n"
            "Alerts, saved jobs, the tracker and settings are on the site:\n{web}"
        ),
        "ask": "Write what to look for. For example: /search product designer in Isfahan",
        "found": "I found {total} jobs for “{query}”:",
        "search": "I found nothing for “{query}”. Try fewer words.",
        "more": "All results: {link}",
        "unavailable": "I cannot search right now. Try again in a moment.",
        "alert": "I cannot make alerts in this bot yet. Make one here with your Resana account:\n{link}",
        "saved": "I cannot show saved jobs in this bot yet. See them here:\n{link}",
        "tracker": "I cannot show your applications in this bot yet. See them here:\n{link}",
        "settings": "I cannot change settings in this bot yet. Change them here:\n{link}",
        "remote": "Remote",
        "toman": "{amount} million toman",
        "range": "{low} to {high}",
    },
}
PAGES = {"alert": "/alerts", "saved": "/saved", "tracker": "/tracker", "settings": "/settings"}


def web_url() -> str:
    return os.environ.get("PUBLIC_WEB_URL", "http://localhost:3310").rstrip("/")


@dataclass(frozen=True)
class BotResponse:
    text: str
    locale: str


class LocalizedMessages:
    def say(self, key: str, locale: str, **values: Any) -> str:
        return MESSAGES[locale if locale in MESSAGES else "fa"][key].format(**values)

    def get_response(self, command: str, locale: str = "fa", parameters: dict[str, Any] | None = None) -> BotResponse:
        locale = locale if locale in MESSAGES else "fa"
        command = command.lstrip("/")
        if command not in MESSAGES[locale] or command in ("found", "more", "range", "remote", "toman"):
            command = "help"
        page = f"{web_url()}{PAGES.get(command, '')}"
        query = (parameters or {}).get("query", "")
        return BotResponse(self.say(command, locale, web=web_url(), link=page, query=query), locale)

    def _money(self, locale: str, low: int | None, high: int | None) -> str | None:
        """The API gives rials a month."""

        def million(rials: int) -> str:
            return self.say("toman", locale, amount=f"{rials / 10_000_000:g}")

        if low and high and low != high:
            return self.say("range", locale, low=f"{low / 10_000_000:g}", high=million(high))
        return million(high or low or 0) if low or high else None

    def results(self, query: str, answer: dict[str, Any], locale: str, link: str) -> BotResponse:
        jobs = answer["jobs"]
        if not jobs:
            return self.get_response("search", locale, {"query": query})
        lines = [self.say("found", locale, query=query, total=answer["total"])]
        for number, job in enumerate(jobs, 1):
            facts = [
                job["company"],
                job["location_city"],
                self.say("remote", locale) if job["is_remote"] else None,
                self._money(locale, job["salary_min"], job["salary_max"]),
            ]
            lines.append(f"\n{number}. {job['title']}")
            if known := " · ".join(f for f in facts if f):
                lines.append(known)
            lines.append(f"{web_url()}/jobs/{job['id']}")
        if answer["total"] > len(jobs):
            lines.append("\n" + self.say("more", locale, link=link))
        return BotResponse("\n".join(lines), locale)
