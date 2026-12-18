"""One definition of the job filters, used by search, by alert previews and by the alert worker."""

import json
from datetime import datetime, timedelta
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import ColumnElement, String, Text, and_, cast, false, func, or_

from jaryan_common.clock import to_utc, utcnow
from jaryan_common.models import SCAM_HIDDEN, CanonicalJob
from jaryan_common.text import fold, like, normalize, search_text, tokens

RemoteMode = Literal["onsite", "hybrid", "remote"]
Window = Literal["24h", "3d", "7d", "30d"]
WINDOWS = {
    "24h": timedelta(days=1),
    "3d": timedelta(days=3),
    "7d": timedelta(days=7),
    "30d": timedelta(days=30),
}


# the letters of ``fold``, one for one; what has no partner at the end is taken out
_FROM = "يىئكةۀؤإأآٱ\u200c۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩" + "".join(
    map(chr, (*range(0x064B, 0x0653), 0x0670, 0x0640, 0x200E, 0x200F))
)
_TO = "یییکههواااا 01234567890123456789"


class JobFilters(BaseModel):
    """An unknown filter is refused, so that nobody gets results that quietly ignore what they asked for."""

    model_config = ConfigDict(extra="forbid")

    location_city: list[str] = Field(default_factory=list, max_length=20)
    remote_mode: list[RemoteMode] = Field(default_factory=list, max_length=3)
    is_remote: bool | None = None
    seniority_level: list[str] = Field(default_factory=list, max_length=10)
    employment_type: list[str] = Field(default_factory=list, max_length=10)
    skills: list[str] = Field(default_factory=list, max_length=30)
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    posted_within: Window | None = None
    posted_after: datetime | None = None
    company: str | None = Field(default=None, max_length=255)
    employer_id: str | None = Field(default=None, max_length=64)
    negative_titles: list[str] = Field(default_factory=list, max_length=50)
    negative_employers: list[str] = Field(default_factory=list, max_length=50)

    @field_validator(
        "location_city",
        "remote_mode",
        "seniority_level",
        "employment_type",
        "skills",
        "negative_titles",
        "negative_employers",
        mode="before",
    )
    @classmethod
    def _one_or_many(cls, value: Any) -> Any:
        return [] if value is None else [value] if isinstance(value, str) else value


class JobLike(Protocol):
    title: Any
    company: Any
    employer_id: Any
    location_city: Any
    is_remote: Any
    remote_mode: Any
    seniority_level: Any
    employment_type: Any
    skills: Any
    salary_min: Any
    salary_max: Any
    search_text: Any
    published_at: Any


def job_matches(job: JobLike, query: str | None, filters: JobFilters) -> bool:
    """The same decision as ``conditions`` below, for one job in memory."""
    text = job.search_text or search_text(job.title, job.company)
    words = tokens(query)
    if any(word not in text for word in words) or (query and query.strip() and not words):
        return False
    title, company = fold(job.title), fold(job.company)
    if any(fold(word) in title for word in filters.negative_titles if word.strip()):
        return False
    if company and any(fold(word) in company for word in filters.negative_employers if word.strip()):
        return False
    if filters.company and fold(filters.company) not in company:
        return False
    if filters.employer_id and filters.employer_id != str(job.employer_id):
        return False
    city = fold(job.location_city)
    if filters.location_city and not any(fold(c) == city for c in filters.location_city):
        return False
    if filters.is_remote is not None and filters.is_remote != bool(job.is_remote):
        return False
    if filters.remote_mode and job.remote_mode not in filters.remote_mode:
        return False
    if filters.seniority_level and job.seniority_level not in filters.seniority_level:
        return False
    if filters.employment_type and job.employment_type not in filters.employment_type:
        return False
    if filters.skills:
        have = {normalize(s) for s in job.skills or []}
        if not have & {normalize(s) for s in filters.skills}:
            return False
    top, bottom = job.salary_max or job.salary_min, job.salary_min or job.salary_max
    if filters.salary_min is not None and (top is None or top < filters.salary_min):
        return False
    if filters.salary_max is not None and (bottom is None or bottom > filters.salary_max):
        return False
    since = _since(filters)
    return since is None or job.published_at >= since


def _since(filters: JobFilters) -> datetime | None:
    if filters.posted_within:
        return utcnow() - WINDOWS[filters.posted_within]
    if filters.posted_after:
        return to_utc(filters.posted_after)
    return None


def visible() -> ColumnElement[bool]:
    """Open jobs that a visitor may see in a list."""
    return and_(CanonicalJob.status == "active", CanonicalJob.scam_score < SCAM_HIDDEN)


def folded(column: Any) -> ColumnElement[str]:
    """``fold`` in the database, for one column."""
    return func.lower(func.translate(func.coalesce(column, ""), _FROM, _TO))


def conditions(query: str | None, filters: JobFilters) -> list[ColumnElement[bool]]:
    found: list[ColumnElement[bool]] = [
        CanonicalJob.search_text.like(like(word), escape="\\") for word in tokens(query)[:20]
    ]
    if query and query.strip() and not tokens(query):  # signs only
        found.append(false())
    title, company = folded(CanonicalJob.title), folded(CanonicalJob.company)
    for word in filters.negative_titles:
        if word.strip():
            found.append(title.not_like(like(fold(word)), escape="\\"))
    for word in filters.negative_employers:
        if word.strip():
            found.append(company.not_like(like(fold(word)), escape="\\"))
    if filters.company:
        found.append(company.like(like(fold(filters.company)), escape="\\"))
    if filters.employer_id:
        found.append(cast(CanonicalJob.employer_id, String) == filters.employer_id)
    if filters.location_city:
        found.append(folded(CanonicalJob.location_city).in_([fold(c) for c in filters.location_city]))
    if filters.is_remote is not None:
        found.append(CanonicalJob.is_remote.is_(filters.is_remote))
    if filters.remote_mode:
        found.append(CanonicalJob.remote_mode.in_(filters.remote_mode))
    if filters.seniority_level:
        found.append(CanonicalJob.seniority_level.in_(filters.seniority_level))
    if filters.employment_type:
        found.append(CanonicalJob.employment_type.in_(filters.employment_type))
    if filters.skills:
        listed = func.lower(cast(CanonicalJob.skills, Text))
        found.append(or_(*(listed.like(like(_json_word(s)), escape="\\") for s in filters.skills)))
    if filters.salary_min is not None:
        found.append(func.coalesce(CanonicalJob.salary_max, CanonicalJob.salary_min) >= filters.salary_min)
    if filters.salary_max is not None:
        found.append(func.coalesce(CanonicalJob.salary_min, CanonicalJob.salary_max) <= filters.salary_max)
    since = _since(filters)
    if since is not None:
        found.append(CanonicalJob.published_at >= since)
    return found


def _json_word(skill: str) -> str:
    """A skill as it is written inside the stored JSON list, quotes included, so ``java`` is not ``javascript``."""
    return json.dumps(normalize(skill)).lower()
