"""The words of an alert, in Persian and English."""

from dataclasses import dataclass
from datetime import datetime

from jaryan_common.models import CanonicalJob

DIGEST_LENGTH = 10
_PERSIAN = str.maketrans("0123456789,.", "۰۱۲۳۴۵۶۷۸۹٬٫")


@dataclass(frozen=True)
class Message:
    title: str
    body: str
    link: str


def _number(value: int | float, locale: str) -> str:
    text = f"{value:,}" if isinstance(value, int) else f"{value:g}"
    return text.translate(_PERSIAN) if locale == "fa" else text


def _money(amount: int, locale: str) -> str:
    toman = amount // 10
    if toman >= 1_000_000:
        value = _number(toman / 1_000_000, locale)
        return f"{value} میلیون" if locale == "fa" else f"{value} million"
    return _number(toman, locale)


def salary(job: CanonicalJob, locale: str) -> str | None:
    low, high = job.salary_min, job.salary_max
    if not low and not high:
        return None
    unit = "تومان" if locale == "fa" else "toman"
    if low and high and low != high:
        joiner = "تا" if locale == "fa" else "to"
        return f"{_money(low, locale)} {joiner} {_money(high, locale)} {unit}"
    return f"{_money(high or low or 0, locale)} {unit}"


def line(job: CanonicalJob, locale: str) -> str:
    remote = {"fa": "دورکاری", "en": "Remote"}[locale] if job.is_remote else None
    parts = [job.title, job.company, job.location_city, remote, salary(job, locale)]
    return " · ".join(p for p in parts if p)


def instant(job: CanonicalJob, *, alert_name: str, locale: str, web: str) -> Message:
    title = f"فرصت شغلی جدید: {job.title}" if locale == "fa" else f"New job: {job.title}"
    why = f"برای هشدار «{alert_name}»" if locale == "fa" else f"For your alert “{alert_name}”"
    source = job.sources[0].source_name if job.sources else None
    origin = (f"منبع: {source}" if locale == "fa" else f"Source: {source}") if source else None
    body = "\n".join(p for p in (line(job, locale), origin, why) if p)
    return Message(title, body, f"{web}/jobs/{job.id}")


def digest(jobs: list[CanonicalJob], *, alert_name: str, locale: str, web: str) -> Message:
    count = len(jobs)
    if locale == "fa":
        title = f"{_number(count, locale)} آگهی جدید برای «{alert_name}»"
    else:
        title = f"{count} new jobs for “{alert_name}”"
    lines = [f"- {line(job, locale)}" for job in jobs[:DIGEST_LENGTH]]
    if count > DIGEST_LENGTH:
        rest = count - DIGEST_LENGTH
        lines.append(f"و {_number(rest, locale)} آگهی دیگر" if locale == "fa" else f"and {rest} more")
    return Message(title, "\n".join(lines), f"{web}/alerts")


def digest_key(alert_id: object, channel: str, due: datetime) -> str:
    return f"digest-{alert_id}-{channel}-{due:%Y%m%d%H%M}"
