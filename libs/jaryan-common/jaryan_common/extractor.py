"""Rules that read structured fields out of a posting's text.

There is no language model here. What the text does not state stays empty: a wrong salary or city is worse than none.
"""

import re
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field

from jaryan_common.text import normalize

CITIES = {
    "تهران": ("tehran",),
    "کرج": ("karaj",),
    "اصفهان": ("isfahan", "esfahan"),
    "شیراز": ("shiraz",),
    "مشهد": ("mashhad",),
    "تبریز": ("tabriz",),
    "قزوین": ("qazvin",),
    "قم": ("qom",),
    "اهواز": ("ahvaz",),
    "رشت": ("rasht",),
    "کرمان": ("kerman",),
    "کرمانشاه": ("kermanshah",),
    "یزد": ("yazd",),
    "ارومیه": ("urmia",),
    "همدان": ("hamedan",),
    "اراک": ("arak",),
    "زنجان": ("zanjan",),
    "ساری": ("sari",),
    "گرگان": ("gorgan",),
    "سمنان": ("semnan",),
    "بندرعباس": ("bandar abbas", "بندر عباس"),
    "بوشهر": ("bushehr",),
    "سنندج": ("sanandaj",),
    "خرم آباد": ("khorramabad",),
    "اردبیل": ("ardabil",),
    "زاهدان": ("zahedan",),
    "کیش": ("kish",),
    "قشم": ("qeshm",),
}
SKILLS = {
    "Python": ("پایتون",),
    "Django": ("جنگو",),
    "FastAPI": (),
    "Flask": (),
    "Java": ("جاوا",),
    "Spring": (),
    "Kotlin": ("کاتلین",),
    "JavaScript": ("جاوا اسکریپت", "جاوااسکریپت"),
    "TypeScript": ("تایپ اسکریپت",),
    "React": ("ری اکت", "ری‌اکت", "react.js", "reactjs"),
    "Vue": ("vue.js", "vuejs"),
    "Angular": ("انگولار",),
    "Node.js": ("nodejs", "نود جی اس"),
    "Next.js": ("nextjs",),
    "PHP": (),
    "Laravel": ("لاراول",),
    "WordPress": ("وردپرس",),
    "Go": ("golang", "گولنگ"),
    "Rust": (),
    "C++": (),
    "C#": ("سی شارپ",),
    ".NET": ("dotnet", "دات نت"),
    "Swift": ("سوییفت",),
    "Flutter": ("فلاتر",),
    "Android": ("اندروید",),
    "SQL": (),
    "MySQL": (),
    "PostgreSQL": ("postgres",),
    "MongoDB": (),
    "Redis": (),
    "Elasticsearch": (),
    "Kafka": (),
    "Docker": ("داکر",),
    "Kubernetes": ("کوبرنتیز", "k8s"),
    "AWS": (),
    "Azure": (),
    "Linux": ("لینوکس",),
    "Git": ("گیت",),
    "CI/CD": (),
    "Figma": ("فیگما",),
    "Photoshop": ("فتوشاپ",),
    "Illustrator": ("ایلوستریتور",),
    "UI/UX": ("ui ux",),
    "SEO": ("سئو",),
    "Excel": ("اکسل",),
    "Power BI": (),
    "ICDL": (),
    "AutoCAD": ("اتوکد",),
    "SolidWorks": ("سالیدورکس",),
}
# "go" and "swift" are also plain English words, so these are read only when written as names
CASED = {"Go": re.compile(r"(?<![\w+#.])Go(?![\w+#])"), "Swift": re.compile(r"(?<![\w+#.])Swift(?![\w+#])")}

_NUMBER = r"\d[\d,،٬.]*"
_UNIT = r"(?:میلیون|هزار|million)?"
_SALARY = re.compile(
    rf"(?P<low>{_NUMBER})\s*(?P<unit1>{_UNIT})\s*(?:(?:تا|الی|to|-|–)\s*(?P<high>{_NUMBER})\s*(?P<unit2>{_UNIT})\s*)?"
    r"(?P<currency>تومان|تومن|ریال|toman|rial|irr)"
)
_PAY = re.compile(r"حقوق|دستمزد|دریافتی|salary|پرداختی")
_OTHER_PERIOD = re.compile(
    r"روزانه|روزی|ساعتی|ساعت|سالانه|سالیانه|هفتگی|هفته|در روز|در سال|per hour|hourly|per year|yearly|daily"
)
MONTHLY_IRR = range(20_000_000, 50_000_000_000)  # outside this a number is a typo or something else
_FACTOR = {"میلیون": 1_000_000, "million": 1_000_000, "هزار": 1_000, "": 1}


class ExtractionStatus(str, Enum):
    COMPLETED = "completed"
    FAILED = "failed"


class JobSchemaConstraints(BaseModel):
    required_fields: list[str] = Field(default=["title", "company", "location", "published_at"])
    optional_fields: list[str] = Field(default=["description", "salary", "skills", "employment_type"])
    max_field_lengths: dict[str, int] = Field(
        default={"title": 255, "company": 255, "location": 255, "description": 50_000, "salary": 100}
    )


@dataclass
class JobDraft:
    title: str
    company: str | None = None
    location: str | None = None
    city: str | None = None
    remote_mode: str | None = None
    employment_type: str | None = None
    seniority: str | None = None
    salary_min: int | None = None  # rials a month
    salary_max: int | None = None
    skills: list[str] = field(default_factory=list)
    description: str = ""
    published_at: datetime | None = None


@dataclass
class ExtractionResult:
    status: ExtractionStatus
    draft: JobDraft | None = None
    error: str | None = None
    missing: list[str] = field(default_factory=list)


def word(term: str) -> str:
    return rf"(?<![\w+#.]){re.escape(normalize(term))}(?![\w+#])"


CITY_RULES = {city: re.compile("|".join(word(t) for t in (city, *aliases))) for city, aliases in CITIES.items()}
SKILL_RULES = {
    name: re.compile("|".join(word(t) for t in ((*aliases,) if name in CASED else (name, *aliases))) or r"(?!)")
    for name, aliases in SKILLS.items()
}


def amount(number: str, unit: str) -> int | None:
    digits = re.sub(r"[,،٬]", "", number).rstrip(".")
    try:
        return int(float(digits) * _FACTOR[unit]) if digits.count(".") < 2 else None
    except ValueError:
        return None


class AIJobExtractor:
    """The name is historical; every decision below is a rule that can be read."""

    def __init__(self, constraints: JobSchemaConstraints | None = None) -> None:
        self.constraints = constraints or JobSchemaConstraints()
        self.persian_patterns = {
            "company": [r"(?:شرکت|کمپانی|کارفرما)\s*[:：]\s*([^،\n|]+)", r"استخدام در (?:شرکت|گروه)\s+([^،.\n|]+)"],
            "location": [r"(?:محل کار|موقعیت مکانی|شهر)\s*[:：]\s*([^،\n|]+)"],
            "skills": [name.lower() for name in SKILLS],
        }
        self.english_patterns = {
            "company": [r"(?:company|employer)\s*:\s*([^\n,|]+)"],
            "location": [r"(?:location|based in)\s*:?\s*([^\n,|]+)"],
        }

    def extract(
        self,
        *,
        title: str,
        description: str = "",
        company: str | None = None,
        location: str | None = None,
        published_at: datetime | None = None,
    ) -> ExtractionResult:
        limits = self.constraints.max_field_lengths
        title = " ".join(title.split())
        if not title:
            return ExtractionResult(ExtractionStatus.FAILED, error="the posting has no title")
        description = description.strip()[: limits["description"]]
        company = self._labelled("company", company, description)
        place = self._labelled("location", location, description)
        text = normalize(f"{title}\n{description}")
        head = normalize(f"{title} {place or ''}")
        low, high = self.salary(f"{title}\n{description}")
        draft = JobDraft(
            title=title[: limits["title"]],
            company=company[: limits["company"]] if company else None,
            location=place[: limits["location"]] if place else None,
            city=self.city(place, title, description),
            remote_mode=self.remote_mode(head) or self.remote_mode(text),
            employment_type=self.employment_type(text),
            seniority=self.seniority(title),
            salary_min=low,
            salary_max=high,
            skills=self.skills(f"{title}\n{description}"),
            description=description,
            published_at=published_at,
        )
        found = {"title": title, "company": company, "location": place, "published_at": published_at}
        missing = [name for name in self.constraints.required_fields if not found.get(name)]
        return ExtractionResult(ExtractionStatus.COMPLETED, draft, missing=missing)

    def _labelled(self, name: str, given: str | None, description: str) -> str | None:
        """The source's own field, or a line of the text that is labelled as such."""
        if given and given.strip():
            return " ".join(given.split())
        for pattern in (*self.persian_patterns[name], *self.english_patterns[name]):
            if match := re.search(pattern, description, re.IGNORECASE):
                value = " ".join(match.group(1).split()).strip(" .-–*")
                if 1 < len(value) <= 100:
                    return value
        return None

    def city(self, place: str | None, title: str, description: str = "") -> str | None:
        for text in (place, title):
            for name, rule in CITY_RULES.items():
                if rule.search(normalize(text)):
                    return name
        # in running text a city is the workplace only when it is named as one
        workplace = re.search(r"(?:محل کار|استخدام در|در شهر|دفتر|based in|office in)(.{0,60})", normalize(description))
        if workplace:
            for name, rule in CITY_RULES.items():
                if rule.search(workplace.group(1)):
                    return name
        return None

    def remote_mode(self, text: str) -> str | None:
        if re.search(
            r"(?:بدون|عدم|فاقد)(?: امکان)? (?:دورکاری|ریموت)|دورکاری (?:نداریم|ندارد)|(?:not|no) remote", text
        ):
            return "onsite"
        if re.search(r"هیبرید|hybrid|امکان دورکاری|ترکیبی از حضور|نیمه دورکار|پاره وقت دورکار", text):
            return "hybrid"
        if re.search(r"دورکار|دور کار|ریموت|(?<!\w)remote(?!\w)", text):
            return "remote"
        if re.search(r"حضوری|on-?site", text):
            return "onsite"
        return None

    def employment_type(self, text: str) -> str | None:
        rules = (
            ("internship", r"کارآموز|کاراموز|internship|(?<!\w)intern(?!\w)"),
            ("freelance", r"فریلنس|پروژه ای|freelance"),
            ("part_time", r"پاره وقت|نیمه وقت|part[- ]time"),
            ("contract", r"قراردادی|contractor|fixed[- ]term"),
            ("full_time", r"تمام وقت|full[- ]time"),
        )
        return next((name for name, rule in rules if re.search(rule, text)), None)

    def seniority(self, title: str) -> str | None:
        rules = (
            ("intern", r"کارآموز|کاراموز|(?<!\w)intern(?!\w)"),
            ("lead", r"سرپرست|رهبر فنی|(?<!\w)lead(?!\w)|head of|مدیر فنی"),
            ("senior", r"ارشد|سینیور|(?<!\w)(?:senior|sr)(?!\w)"),
            ("junior", r"جونیور|(?<!\w)(?:junior|jr)(?!\w)"),
            ("mid", r"میدلول|(?<!\w)mid(?:[- ]level)?(?!\w)"),
        )
        return next((name for name, rule in rules if re.search(rule, normalize(title))), None)

    def skills(self, text: str) -> list[str]:
        plain = normalize(text)
        return [
            name
            for name, rule in SKILL_RULES.items()
            if rule.search(plain) or (name in CASED and CASED[name].search(text))
        ]

    def salary(self, text: str) -> tuple[int | None, int | None]:
        """A monthly salary in rials. Only an amount with its currency, close after a word for pay, is read."""
        plain = normalize(text)
        for match in _SALARY.finditer(plain):
            before, around = (
                plain[max(0, match.start() - 50) : match.start()],
                plain[match.start() - 15 : match.end() + 15],
            )
            if not _PAY.search(before) or _OTHER_PERIOD.search(
                around if match.start() >= 15 else plain[: match.end() + 15]
            ):
                continue
            unit = match["unit2"] or match["unit1"]
            rate = 1 if match["currency"] in ("ریال", "rial", "irr") else 10
            low = amount(match["low"], match["unit1"] or (unit if match["high"] else ""))
            high = amount(match["high"], match["unit2"] or unit) if match["high"] else None
            low, high = (v * rate if v is not None else None for v in (low, high))
            if low not in MONTHLY_IRR or (high is not None and (high not in MONTHLY_IRR or low is None or high < low)):
                continue
            if high is None and re.search(r"(?:تا سقف|حداکثر|up to)\s*$", before):
                return None, low
            return low, high
        return None, None
