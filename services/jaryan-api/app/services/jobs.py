"""Reading jobs. The REST routes and the MCP tools both come through here."""

import logging
import uuid
from collections.abc import Sequence
from typing import Any, Literal

from jaryan_common.errors import Problem
from jaryan_common.extractor import AIJobExtractor
from jaryan_common.matching import JobFilters, conditions, folded, visible
from jaryan_common.models import SCAM_FLAGGED, SCAM_HIDDEN, CanonicalJob, JobSource, RawPosting, Source, SourcePolicy
from jaryan_common.outbox import QUALITY
from jaryan_common.scam_detection import warnings
from jaryan_common.text import like, tokens
from sqlalchemy import Select, and_, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.schemas.jobs import (
    EmployerCard,
    FacetItem,
    JobCard,
    JobDetails,
    JobFacets,
    JobSearchResponse,
    JobSourceCard,
    JobWarning,
)

logger = logging.getLogger(__name__)
Sort = Literal["relevance", "date_desc", "date_asc", "salary_desc", "salary_asc"]
SUMMARY_LENGTH = 300


def _sources(job: CanonicalJob) -> list[JobSourceCard]:
    return [
        JobSourceCard(
            id=str(s.id),
            source_slug=s.source_slug,
            source_name=s.source_name,
            source_url=s.source_url,
            is_canonical=s.is_canonical,
        )
        for s in sorted(job.sources, key=lambda s: (not s.is_canonical, s.first_seen_at))
    ]


def _card_fields(job: CanonicalJob) -> dict[str, Any]:
    return {
        "id": str(job.id),
        "title": job.title,
        "company": job.company,
        "employer_id": str(job.employer_id) if job.employer_id else None,
        "location_city": job.location_city,
        "is_remote": job.is_remote,
        "remote_mode": job.remote_mode,
        "employment_type": job.employment_type,
        "seniority_level": job.seniority_level,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "salary_currency": job.salary_currency if job.salary_min or job.salary_max else None,
        "skills": job.skills or [],
        "published_at": job.published_at,
        "first_seen_at": job.first_seen_at,
        "source_count": len(job.sources),
        "flags": ["needs-care"] if job.scam_score >= SCAM_FLAGGED else [],
        "url": f"{settings.PUBLIC_WEB_URL.rstrip('/')}/jobs/{job.id}",
        "sources": _sources(job),
    }


def card(job: CanonicalJob) -> JobCard:
    return JobCard(**_card_fields(job))


def out_url(job_id: uuid.UUID | str) -> str:
    return f"{settings.PUBLIC_API_URL.rstrip('/')}/v1/jobs/{job_id}/out"


def details(job: CanonicalJob) -> JobDetails:
    text = job.description or None
    full = job.display_full_text or text is None or len(text) <= SUMMARY_LENGTH
    employer = job.employer_rel
    return JobDetails(
        **_card_fields(job),
        status=job.status,
        closed_at=job.closed_at,
        closed_reason=job.closed_reason,
        location=job.location,
        description=text if full or text is None else text[:SUMMARY_LENGTH].rsplit(" ", 1)[0] + "…",
        description_mode="full" if full else "summary",
        quality_tier=QUALITY[job.quality_tier],
        employer=EmployerCard(
            id=str(employer.id),
            name_fa=employer.name_fa,
            name_en=employer.name_en,
            website_domain=employer.website_domain,
        )
        if employer
        else None,
        out_url=out_url(job.id),
        warnings=[JobWarning(**found) for found in warnings(f"{job.title}\n{text or ''}")],
    )


async def _add_source_facts(db: AsyncSession, jobs: Sequence[JobDetails]) -> None:
    """Compare original postings in one query. Never substitute canonical values for absent evidence."""
    links = {uuid.UUID(s.id): s for job in jobs for s in job.sources}
    if not links:
        return
    records = await db.execute(
        select(JobSource.id, RawPosting, Source.access_mode, SourcePolicy.allowed_access_modes)
        .join(RawPosting, JobSource.raw_posting_id == RawPosting.id)
        .join(Source, Source.id == RawPosting.source_id)
        .join(SourcePolicy, SourcePolicy.source_id == Source.id)
        .where(
            JobSource.id.in_(links),
            JobSource.source_id == Source.id,
            JobSource.source_url == RawPosting.url,
            Source.status == "active",
            SourcePolicy.redistribution.is_(True),
            RawPosting.status == "done",
        )
    )
    extractor = AIJobExtractor()
    for key, raw, mode, allowed in records:
        if mode not in allowed:
            continue
        draft = extractor.extract(title=raw.title, description=raw.description, location=raw.location).draft
        if draft is None:
            continue
        card = links[key]
        card.location = draft.location or draft.city
        card.salary_min_irr, card.salary_max_irr = draft.salary_min, draft.salary_max
        card.processed_at, card.last_seen_at = raw.processed_at, raw.last_seen_at


async def read_details(db: AsyncSession, job_id: uuid.UUID) -> JobDetails:
    result = details(await get_visible(db, job_id))
    await _add_source_facts(db, [result])
    return result


async def get_visible(db: AsyncSession, job_id: uuid.UUID, *, open_only: bool = False) -> CanonicalJob:
    """A job that may be shown. A closed one still opens, because people saved and tracked it; a hidden one does not."""
    job = (
        await db.execute(
            select(CanonicalJob)
            .where(CanonicalJob.id == job_id)
            .options(selectinload(CanonicalJob.sources), selectinload(CanonicalJob.employer_rel))
        )
    ).scalar_one_or_none()
    if job is None or job.status == "hidden" or job.scam_score >= SCAM_HIDDEN:
        raise Problem(404, "job-not-found")
    if open_only and job.status != "active":
        raise Problem(404, "job-not-found")
    return job


def _ordered(query: Select[Any], sort: Sort, text: str | None) -> Select[Any]:
    salary = func.coalesce(CanonicalJob.salary_max, CanonicalJob.salary_min)
    newest = (CanonicalJob.published_at.desc(), CanonicalJob.id)
    if sort == "date_asc":
        return query.order_by(CanonicalJob.published_at.asc(), CanonicalJob.id)
    if sort == "salary_desc":
        return query.order_by(salary.desc().nulls_last(), *newest)
    if sort == "salary_asc":
        return query.order_by(salary.asc().nulls_last(), *newest)
    words = tokens(text)
    if sort == "relevance" and words:
        title = folded(CanonicalJob.title)
        in_title = sum(
            (case((title.like(like(w), escape="\\"), 1), else_=0) for w in words[1:]),
            case((title.like(like(words[0]), escape="\\"), 1), else_=0),
        )
        return query.order_by(in_title.desc(), *newest)
    return query.order_by(*newest)


async def _facets(db: AsyncSession, where: Sequence[Any]) -> JobFacets:
    async def top(column: Any) -> list[FacetItem]:
        rows = await db.execute(
            select(column, func.count())
            .where(*where, column.is_not(None))
            .group_by(column)
            .order_by(func.count().desc(), column)
            .limit(10)
        )
        return [FacetItem(value=value, count=count) for value, count in rows]

    remote = await db.scalar(select(func.count()).select_from(CanonicalJob).where(*where, CanonicalJob.is_remote))
    return JobFacets(
        cities=await top(CanonicalJob.location_city),
        seniority_levels=await top(CanonicalJob.seniority_level),
        remote_count=remote or 0,
    )


async def search(
    db: AsyncSession,
    *,
    query: str | None = None,
    filters: JobFilters | None = None,
    sort: Sort = "relevance",
    page: int = 1,
    page_size: int = 20,
    facets: bool = True,
) -> JobSearchResponse:
    from app.search.builder import JobQueryValidator, SearchService

    ok, error = JobQueryValidator().validate_search_params(page, page_size, query)
    if not ok:
        raise Problem(422, "invalid-filter", error)
    filters = filters or JobFilters()
    where = [visible(), *conditions(query, filters)]
    offset = (page - 1) * page_size
    by_id: dict[uuid.UUID, CanonicalJob]

    ranked = await SearchService().ranked_ids(query, filters, sort=sort, offset=offset, size=page_size)
    if ranked is not None:
        # the index only ranks: what may be shown is decided here, on the database
        ids, total = ranked
        found = await db.execute(
            select(CanonicalJob).where(CanonicalJob.id.in_(ids), visible()).options(selectinload(CanonicalJob.sources))
        )
        by_id = {job.id: job for job in found.scalars()}
        jobs = [by_id[i] for i in ids if i in by_id]
    else:
        total = await db.scalar(select(func.count()).select_from(CanonicalJob).where(*where)) or 0
        found = await db.execute(
            _ordered(select(CanonicalJob).where(*where), sort, query)
            .options(selectinload(CanonicalJob.sources))
            .offset(offset)
            .limit(page_size)
        )
        jobs = list(found.scalars())
    return JobSearchResponse(
        jobs=[card(job) for job in jobs],
        total=total,
        page=page,
        page_size=page_size,
        facets=await _facets(db, where) if facets else JobFacets(),
    )


async def batch(db: AsyncSession, ids: list[str]) -> dict[str, JobDetails | None]:
    """For Core and sibling products. An unknown or hidden job is ``null``, so a mirror knows to drop it."""
    wanted: dict[str, uuid.UUID | None] = {}
    for value in ids:
        try:
            wanted[value] = uuid.UUID(value)
        except ValueError:
            wanted[value] = None
    rows = await db.execute(
        select(CanonicalJob)
        .where(
            CanonicalJob.id.in_([i for i in wanted.values() if i]),
            and_(CanonicalJob.status != "hidden", CanonicalJob.scam_score < SCAM_HIDDEN),
        )
        .options(selectinload(CanonicalJob.sources), selectinload(CanonicalJob.employer_rel))
    )
    found = {job.id: details(job) for job in rows.scalars()}
    await _add_source_facts(db, list(found.values()))
    return {value: found.get(ident) if ident else None for value, ident in wanted.items()}


def best_source(job: CanonicalJob, source_id: str | None = None) -> JobSource | None:
    """The source the caller chose, else the employer's own page, else an ATS, else the first one seen."""
    if source_id:
        return next((s for s in job.sources if str(s.id) == source_id), None)
    order = sorted(job.sources, key=lambda s: (not s.is_canonical, s.source_type != "ats", s.first_seen_at))
    return order[0] if order else None
