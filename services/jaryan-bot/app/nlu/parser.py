"""Reads what somebody asks the bot, in Persian or English, with rules."""

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

_LETTERS = str.maketrans("يكة۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٬٫", "یکه01234567890123456789,.")

COMMANDS = {
    "start": r"/start\b|شروع$|سلام$|(?:hello|hi)$",
    "help": r"/help\b|راهنما$|کمک$|help$",
    "search": r"/(?:search|find)\b|جستجوی?\b|جست‌وجوی?\b|(?:search|find)\b(?: for\b)?",
    "alert": r"/alerts?\b|هشدار\b|(?:create )?alert\b",
    "settings": r"/settings?\b|تنظیمات$|settings$",
    "saved": r"/(?:saved|list)\b|ذخیره شده‌ها$|saved$",
    "tracker": r"/tracker\b|ردیاب(?:ی)?$|tracker$",
}
# Persian name of a city, as jobs carry it -> other spellings
CITIES = {
    "تهران": "tehran",
    "اصفهان": "isfahan",
    "مشهد": "mashhad",
    "شیراز": "shiraz",
    "تبریز": "tabriz",
    "کرج": "karaj",
    "قم": "qom",
    "اهواز": "ahvaz",
    "رشت": "rasht",
    "کرمانشاه": "kermanshah",
    "ارومیه": "urmia",
    "زاهدان": "zahedan",
    "همدان": "hamedan",
    "کرمان": "kerman",
    "یزد": "yazd",
    "اردبیل": "ardabil",
    "بندرعباس": "bandar abbas",
    "اراک": "arak",
    "زنجان": "zanjan",
    "سنندج": "sanandaj",
    "قزوین": "qazvin",
    "گرگان": "gorgan",
    "ساری": "sari",
    "بوشهر": "bushehr",
    "سمنان": "semnan",
    "کیش": "kish",
}
CITY_BY_ENGLISH = {english: persian for persian, english in CITIES.items()}
SKILLS = {
    "python": ("python", "پایتون", "پایتن"),
    "react": ("react.js", "reactjs", "react", "ری‌اکت", "ری اکت"),
    "node.js": ("node.js", "nodejs", "node", "نود جی اس", "نودجی‌اس"),
    "django": ("django", "جنگو"),
    "javascript": ("javascript", "جاوااسکریپت", "جاوا اسکریپت"),
    "java": ("java", "جاوا"),
    "typescript": ("typescript", "تایپ‌اسکریپت", "تایپ اسکریپت"),
    "flutter": ("flutter", "فلاتر"),
    "go": ("golang", "گولنگ"),
    "docker": ("docker", "داکر"),
    "kubernetes": ("kubernetes", "k8s", "کوبرنتیز"),
    "php": ("php",),
    "laravel": ("laravel", "لاراول"),
    "sql": ("sql",),
}
_REMOTE = re.compile(r"دور ?کاری|دورکار|ریموت|\bremote\b", re.IGNORECASE)
_NUMBER = r"(?P<number>\d+(?:,\d{3})*(?:\.\d+)?)"
_UNIT = r"(?P<unit>میلیون|هزار|million|m\b|k\b)?\s*(?P<currency>تومان|تومن|ریال|toman|rial|irr)?"
_SALARY = (
    re.compile(
        rf"(?:با )?(?:حقوق\s*)?(?:حداقل|از|بالای|کف|حقوق|minimum|min|at least)\s*[:=]?\s*{_NUMBER}\s*{_UNIT}",
        re.IGNORECASE,
    ),
    re.compile(rf"{_NUMBER}\s*(?P<unit>میلیون|million)\s*(?P<currency>تومان|تومن|ریال|toman|rial|irr)?", re.IGNORECASE),
)
_FILLER = re.compile(r"(?<!\S)(?:در|شهر|با|حقوق|برای|کار|شغل|و|in|with|and|for|jobs?)(?!\S)", re.IGNORECASE)


class Language(str, Enum):
    PERSIAN = "fa"
    ENGLISH = "en"


@dataclass
class ParsedCommand:
    command: str
    language: Language
    parameters: dict[str, Any] = field(default_factory=dict)
    original_text: str = ""


def _word(term: str) -> str:
    return rf"(?<![\w.+#]){re.escape(term)}(?![\w+#])"


class NLUParser:
    def detect_language(self, text: str) -> Language:
        letters = [c for c in text if c.isalpha()]
        persian = sum("؀" <= c <= "ۿ" for c in letters)
        return Language.PERSIAN if not letters or persian / len(letters) > 0.3 else Language.ENGLISH

    def parse(self, text: str | None) -> ParsedCommand | None:
        """``None`` for a message without words. Words without a command are a search."""
        original = (text or "").strip()
        plain = " ".join(original.translate(_LETTERS).split())
        if not plain:
            return None
        command, rest = "search", plain
        for name, pattern in COMMANDS.items():
            if match := re.match(pattern, plain, re.IGNORECASE):
                command, rest = name, plain[match.end() :].strip(" :")
                break
        if command == "search" and plain.startswith("/") and rest == plain:
            command, rest = "help", ""  # a command the bot does not know
        # "/search@JaryanBot" is how a command looks in a group
        rest = re.sub(r"^@\w+\s*", "", rest)
        parameters = self.parameters(rest) if command in ("search", "alert") else {}
        language = self.detect_language(rest if command in ("search", "alert") and rest else plain)
        return ParsedCommand(command, language, parameters, original)

    def parameters(self, text: str) -> dict[str, Any]:
        """What the words mean as filters. ``query`` holds the words that are none."""
        found: dict[str, Any] = {}
        rest = text
        for persian, english in CITIES.items():
            for name in (persian, english):
                if match := re.search(_word(name), rest, re.IGNORECASE):
                    found["location_city"] = persian if name == persian else english.title()
                    rest = f"{rest[: match.start()]} {rest[match.end() :]}"
                    break
            if "location_city" in found:
                break
        if _REMOTE.search(rest):
            found["is_remote"] = True
            rest = _REMOTE.sub(" ", rest)
        for pattern in _SALARY:
            if (match := pattern.search(rest)) and (amount := self._amount(match)):
                found["salary_min"] = amount
                found["salary_unit"] = "rial" if match["currency"] in ("ریال", "rial", "irr") else "toman"
                rest = f"{rest[: match.start()]} {rest[match.end() :]}"
                break
        skills = []
        for name, aliases in SKILLS.items():
            pattern = "|".join(_word(alias) for alias in aliases)
            if re.search(pattern, rest, re.IGNORECASE):
                skills.append(name)
                rest = re.sub(pattern, " ", rest, flags=re.IGNORECASE)
        if skills:
            found["skills"] = skills
        query = " ".join(_FILLER.sub(" ", rest).split()).strip("،,.- ")
        if query:
            found["query"] = query
        return found

    @staticmethod
    def _amount(match: re.Match[str]) -> int | None:
        value = float(match["number"].replace(",", ""))
        unit = (match["unit"] or "").lower()
        if unit in ("میلیون", "million", "m") or (not unit and value < 1000):
            value *= 1_000_000  # "حداقل ۴۰" is forty million toman to everybody
        elif unit in ("هزار", "k"):
            value *= 1_000
        return int(value) or None
