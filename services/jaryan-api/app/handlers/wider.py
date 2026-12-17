"""Jobs beyond Jaryan's own sources, from Core's one search. Nothing of it is stored here."""

import re
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query, Request
from jaryan_common.core_client import CoreError, get_core_client
from jaryan_common.errors import Problem, get_locale
from jaryan_common.extractor import AIJobExtractor
from jaryan_common.pace import allow
from jaryan_common.text import normalize
from pydantic import BaseModel, BeforeValidator

from app.core.deps import Db, JobsReader

router = APIRouter(prefix="/wider-jobs", tags=["Jobs"])
Kind = Literal["full_time", "part_time", "contract", "temporary", "internship", "volunteer"]
WEB = re.compile(r"https?://", re.IGNORECASE)
PROJECT = re.compile(r"فریلنس|پروژه ای|دورکاری پروژه|freelanc", re.IGNORECASE)
LEVELS = AIJobExtractor()


class Pay(BaseModel):
    min: float | None = None
    max: float | None = None
    currency: str | None = None
    period: str | None = None


class Origin(BaseModel):
    source: str
    name: str
    url: str


class WiderJob(BaseModel):
    title: str
    company: str | None
    place: str | None
    remote: bool | None
    type: str | None
    posted_at: str | None
    pay: Pay | None
    pay_text: str | None
    tags: list[str]
    text: str | None
    url: str
    sources: list[Origin]


class SourceState(BaseModel):
    id: str
    name: str
    state: str
    count: int
    fetched_at: str | None = None  # when Core last read it; None: never, or too long ago to show


class WiderJobs(BaseModel):
    ready: bool  # false: Core does not offer this search here
    total: int
    items: list[WiderJob]
    sources: list[SourceState]


def _name(given: Any, locale: str) -> str:
    """Core names a source in both languages."""
    return str(given.get(locale) or given.get("en") or "") if isinstance(given, dict) else str(given or "")


def _job(item: dict[str, Any], names: dict[str, str]) -> WiderJob | None:
    if not WEB.match(str(item.get("url"))):
        return None
    found = [s for s in item.get("sources") or [] if WEB.match(str(s.get("url")))]
    return WiderJob(
        **{k: item.get(k) for k in ("company", "place", "remote", "type", "posted_at", "pay", "pay_text", "text")},
        title=str(item["title"]),
        tags=item.get("tags") or [],
        url=item["url"],
        sources=[Origin(source=s["source"], name=names.get(s["source"], s["source"]), url=s["url"]) for s in found],
    )


def _fits(item: dict[str, Any], *, skills: list[str], level: str | None, pay_from: int | None, projects: bool) -> bool:
    """What Core cannot filter by. As with its own filters, a posting that does not say it is left out."""
    head = f"{item['title']} {' '.join(item.get('tags') or [])}"
    text = normalize(f"{head} {item.get('text') or ''}")
    if not all(re.search(rf"(?<!\w){re.escape(normalize(s))}(?!\w)", text, re.IGNORECASE) for s in skills):
        return False
    if level and LEVELS.seniority(item["title"]) != level:
        return False
    if pay_from:
        pay = item.get("pay") or {}
        if pay.get("currency") != "IRT" or (pay.get("max") or pay.get("min") or 0) < pay_from:
            return False
    # Ponisha lists projects only; elsewhere the posting itself has to say so
    places = " ".join(str(s.get("source")) for s in item.get("sources") or [])
    return not projects or "ponisha" in places or bool(PROJECT.search(normalize(head)))


@router.get("", response_model=WiderJobs)
async def wider_jobs(
    request: Request,
    db: Db,
    principal: JobsReader,
    q: Annotated[str | None, Query(max_length=100)] = None,
    place: Annotated[str | None, Query(max_length=80)] = None,
    company: Annotated[str | None, Query(max_length=80)] = None,
    type: Kind | None = None,
    days: Annotated[
        Literal[0, 1, 3, 7, 14, 30], BeforeValidator(int)
    ] = 0,  # a query holds text, a Literal wants the number
    remote: bool = False,
    pay: bool = False,
    order: Literal["match", "recent"] = "match",
    sources: Annotated[str | None, Query(max_length=400, pattern=r"^[a-z0-9_:,-]*$")] = None,
    skill: Annotated[list[str] | None, Query(max_length=5)] = None,
    level: Literal["intern", "junior", "mid", "senior", "lead"] | None = None,
    pay_from: Annotated[
        int | None, Query(ge=0, description="Toman; the pay of the job or the budget of the project")
    ] = None,
    projects: Annotated[bool, Query(description="Only freelance projects")] = False,
    live: Annotated[
        bool, Query(description="Also ask the sites that search per request; the words leave Resana")
    ] = False,
) -> WiderJobs:
    """Core's filters go to Core; skill, level, pay and projects are read from its answer here."""
    await allow(db, "wider", principal.sub, most=30)
    own = {
        "skills": [s.strip() for s in skill or [] if s.strip()],
        "level": level,
        "pay_from": pay_from,
        "projects": projects,
    }
    asked: dict[str, Any] = {"q": q, "place": place, "company": company, "type": type, "sources": sources}
    query = {k: v for k, v in asked.items() if v} | {"order": order, "limit": 200 if any(own.values()) else 60}
    if days:
        query["days"] = days
    query |= {name: "true" for name, on in (("remote", remote), ("pay", pay), ("live", live)) if on}
    # Core needs the searcher's identity for their connected sources and boards.
    # Product-only agent credentials must never be forwarded as the person.
    token = principal.token if principal.is_human and "core.jobs:read" in principal.scopes else None
    try:
        answer = await get_core_client().call("GET", "/job-search", params=query, job_search_token=token)
    except CoreError as exc:
        if token and exc.status == 401:
            raise Problem(401, "access-expired", "Sign in again to search connected sources") from exc
        if exc.status in (403, 404):
            return WiderJobs(ready=False, total=0, items=[], sources=[])
        if exc.status == 422:
            raise Problem(422, "invalid-filter", exc.detail) from exc
        raise Problem(503, "core-unavailable") from exc
    states = [
        SourceState(
            id=s["id"],
            name=_name(s.get("name"), get_locale(request)),
            state=s.get("state") or "waiting",
            count=s.get("count") or 0,
            fetched_at=s.get("fetched_at"),
        )
        for s in answer["sources"]
        if s.get("state") != "off"  # switched off by the operator: not a source here
    ]
    names = {s.id: s.name for s in states}
    items = [job for item in answer["items"] if _fits(item, **own) and (job := _job(item, names))]
    total = len(items) if any(own.values()) else answer.get("total") or len(items)
    return WiderJobs(ready=True, total=total, items=items[:60], sources=states)
