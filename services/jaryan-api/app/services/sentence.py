"""A search written as a sentence, read into the filters of the search page.

Rules, not a language model: the same sentence always gives the same filters, it works with AI switched off, and the
person sees and can change each of them. Words that no rule knows stay as the words to look for.
"""

import re
from typing import Any

from jaryan_common.extractor import CASED, CITY_RULES, SKILL_RULES, amount
from jaryan_common.text import normalize

_B, _E = r"(?<!\w)", r"(?!\w)"
REMOTE = {
    "onsite": r"حضوری|بدون دورکاری|on-?site",
    "hybrid": r"هیبرید(?:ی)?|ترکیبی|نیمه حضوری|hybrid",
    "remote": r"دورکار(?:ی)?|دور کاری|ریموت|از خانه|از راه دور|remote(?:ly)?",
}
TYPE = {
    "part_time": r"(?:پاره|نیمه) وقت|part[- ]time",
    "full_time": r"تمام وقت|full[- ]time",
    "contract": r"قراردادی|contract",
    "freelance": r"پروژه ای|فریلنس(?:ری)?|freelance",
    "internship": r"کارآموزی|کاراموزی|internship",
}
LEVEL = {
    "intern": r"کارآموز|کاراموز|intern",
    "junior": r"تازه کار|جونیور|مبتدی|junior|entry[- ]level",
    "mid": r"میدلول|میان رده|mid[- ]level",
    "senior": r"ارشد|سینیور|senior",
    "lead": r"سرپرست|لید|team lead|lead",
}
_AGO = r"(?:اخیر|گذشته|پیش)"
WITHIN = {
    "24h": rf"امروز|دیروز|24 ساعت(?: {_AGO})?|today|(?:last|past) 24 hours",
    "3d": rf"(?:3|سه|2|دو|چند) روز {_AGO}|(?:last|past) (?:3|three|few) days",
    "7d": rf"این هفته|هفته {_AGO}|یک هفته(?: {_AGO})?|(?:7|هفت) روز {_AGO}|this week|(?:last|past) (?:week|7 days)",
    "30d": rf"این ماه|ماه {_AGO}|یک ماه(?: {_AGO})?|(?:30|سی) روز {_AGO}|this month|(?:last|past) (?:month|30 days)",
}
_PAY = re.compile(
    r"(?:(?:حقوق|دستمزد|درآمد|salary|pay)(?: ماهانه| ماهی)? )?"
    r"(?:(?P<cap>تا سقف|حداکثر|زیر|کمتر از|up to|under|below|at most) )?"
    r"(?:(?:حداقل|دست کم|بالای|بیشتر از|بیش از|از|over|above|at least|more than|from) )?"
    r"(?P<number>\d[\d,،٬.]*) ?(?:تا|to|-)? ?(?:\d[\d,،٬.]*)? ?(?:میلیون|million|m)(?!\w)"
    r"(?: ?(?P<currency>تومان|تومن|toman|ریال|rial))?(?: (?:به بالا|در ماه|ماهانه|a month|per month|monthly))*"
)
_NOT = re.compile(r"(?:به جز|بجز|به غیر از|غیر از|بدون|except|without|but not) (\S+)")
# what people write around the search itself
_FILLER = re.compile(
    _B + r"(?:من|یک|یه|کارهای|کاری|کار|شغلی|شغل|آگهی های|آگهی|اگهی|استخدام|موقعیت|فرصت|به دنبال|دنبال|می ?خواهم|"
    r"می ?خوام|می ?گردم|پیدا کنید|پیدا کن|نشان بده|لطفا|برای من|برام|که|در|با|به|و|یا|از|تو|توی|شهر|باشد|باشه|هستم|"
    r"سطح|حقوق|i|am|a|an|the|jobs|job|work|role|position|find|me|show|want|need|looking|for|in|at|with|and|or|to|of|"
    r"as|please|that|is|are|posted|city|level|salary)" + _E
)


def read(sentence: str) -> dict[str, Any]:
    """``{query, filters, skipped}``. ``skipped`` holds wishes that the search has no filter for."""
    # the cased names are looked for before the text loses its capitals
    cased = [name for name, rule in CASED.items() if rule.search(sentence)]
    text = normalize(sentence)
    filters: dict[str, Any] = {}
    skipped: list[str] = []

    def take(pattern: str | re.Pattern[str]) -> re.Match[str] | None:
        nonlocal text
        match = re.search(pattern, text)
        if match:
            text = f"{text[: match.start()]} | {text[match.end() :]}"
        return match

    def choices(table: dict[str, str]) -> list[str]:
        return [name for name, pattern in table.items() if take(f"{_B}(?:{pattern}){_E}")]

    if remote := choices(REMOTE):
        filters["remote_mode"] = remote
    while match := take(_NOT):
        skipped.append(match.group(0))
    if match := take(_PAY):
        value = amount(match["number"], "میلیون")
        if value and not match["cap"]:
            filters["salary_min"] = value * (1 if match["currency"] in ("ریال", "rial") else 10)
        else:
            skipped.append(match.group(0).strip())
    if within := choices(WITHIN):
        filters["posted_within"] = within[-1]
    if kinds := choices(TYPE):
        filters["employment_type"] = kinds
    if levels := choices(LEVEL):
        filters["seniority_level"] = levels
    if cities := [name for name, rule in CITY_RULES.items() if take(rule)]:
        filters["location_city"] = cities
    skills = [name for name, rule in SKILL_RULES.items() if take(rule)]
    for name in cased:
        if take(_B + re.escape(name.lower()) + _E):
            skills.append(name)
    if skills:
        filters["skills"] = skills
    text = _FILLER.sub(" ", re.sub(r"[|.,،؛;:!?؟()\"«»]", " ", text))
    return {"query": " ".join(text.split())[:200] or None, "filters": filters, "skipped": skipped}
