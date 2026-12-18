"""From a raw posting to a canonical job, in one transaction with the event that announces it."""

import logging
import uuid

from jaryan_common.clock import utcnow
from jaryan_common.closing import locked_job
from jaryan_common.extractor import AIJobExtractor, ExtractionStatus, JobDraft
from jaryan_common.models import (
    SCAM_FLAGGED,
    SCAM_HIDDEN,
    CanonicalJob,
    Employer,
    JobSource,
    RawPosting,
    ReviewItem,
    Source,
)
from jaryan_common.outbox import job_closed, job_indexed, job_updated
from jaryan_common.scam_detection import ScamDetector
from jaryan_common.text import normalize, search_text
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.pipeline.deduplicator import find_duplicate, signature

logger = logging.getLogger(__name__)
SOURCE = "jaryan-normalizer"
MAX_ATTEMPTS = 3
OFFICIAL_KINDS = frozenset({"greenhouse"})  # an employer's own hiring system
# column of the job -> name in the event contract; columns without one change nothing a mirror shows
ANNOUNCED = {
    "title": "title",
    "salary_min": "salary",
    "salary_max": "salary",
    "remote_mode": "remote_mode",
    "location_city": "locations",
    "seniority_level": "seniority",
    "quality_tier": "quality",
}
extractor, scam = AIJobExtractor(), ScamDetector()


class Rejected(Exception):
    """The posting cannot become a job, however often it is tried."""


async def _employer(session: AsyncSession, name: str | None) -> Employer | None:
    if not name or not (key := normalize(name)[:255]):
        return None
    await session.execute(
        insert(Employer)
        .values(id=uuid.uuid4(), name_fa=name, name_key=key)
        .on_conflict_do_nothing(index_elements=["name_key"])
    )
    return (await session.execute(select(Employer).where(Employer.name_key == key))).scalar_one()


def _values(draft: JobDraft, employer: Employer | None, source: Source, score: float) -> dict[str, object]:
    official = source.claimed_by is not None or source.kind in OFFICIAL_KINDS
    policy = source.policy
    return {
        "title": draft.title,
        "title_original": draft.title,
        "company": draft.company,
        "employer_id": employer.id if employer else None,
        "description": draft.description or None,
        "location": draft.location,
        "location_city": draft.city,
        "is_remote": draft.remote_mode == "remote",
        "remote_mode": draft.remote_mode,
        "employment_type": draft.employment_type,
        "seniority_level": draft.seniority,
        "salary_min": draft.salary_min,
        "salary_max": draft.salary_max,
        "salary_currency": "IRR" if draft.salary_min or draft.salary_max else None,
        "skills": [normalize(skill) for skill in draft.skills],
        "search_text": search_text(
            draft.title, draft.company, draft.city, draft.location, *draft.skills, draft.description
        ),
        "scam_score": score,
        "quality_tier": 1 if score >= SCAM_FLAGGED else 3 if official else 2,
        "redistribution": bool(policy and policy.redistribution),
        "display_full_text": bool(policy and policy.display_full_text),
    }


async def _review(session: AsyncSession, job: CanonicalJob) -> None:
    await session.execute(
        insert(ReviewItem)
        .values(id=uuid.uuid4(), job_id=job.id, origin="scam_score", status="pending", created_at=utcnow())
        .on_conflict_do_nothing(index_elements=["job_id"], index_where=ReviewItem.status != "resolved")
    )


def _link(raw: RawPosting, source: Source, *, canonical: bool) -> JobSource:
    return JobSource(
        source_id=source.id,
        raw_posting_id=raw.id,
        source_slug=source.slug,
        source_name=source.name,
        source_url=raw.url,
        source_type="ats" if source.kind in OFFICIAL_KINDS else "channel" if source.channel_handle else "web",
        is_canonical=canonical,
        first_seen_at=raw.fetched_at,
        raw_snapshot_key=raw.snapshot_key,
    )


async def _rewrite(session: AsyncSession, job: CanonicalJob, values: dict[str, object], sig: list[int]) -> None:
    """The posting a job was made from has changed."""
    was_public = job.status == "active" and job.scam_score < SCAM_HIDDEN
    changed = {name for name, value in values.items() if getattr(job, name) != value}
    if not changed:
        return
    for name in changed:
        setattr(job, name, values[name])
    job.signature, job.alerts_checked_at = sig, None  # an alert that missed it may match now
    job.version += 1
    if job.scam_score >= SCAM_FLAGGED:
        await _review(session, job)
    if job.scam_score >= SCAM_HIDDEN and job.status == "active":
        job.status, job.closed_at, job.closed_reason = "hidden", utcnow(), "scam"
        if was_public:
            job_closed(session, job, "scam", source=SOURCE)
        return
    told = sorted({ANNOUNCED[name] for name in changed if name in ANNOUNCED})
    if was_public and told:
        job_updated(session, job, told, source=SOURCE)


async def process(session: AsyncSession, raw: RawPosting) -> CanonicalJob:
    """``raw`` is locked by the caller, who commits."""
    source = (
        await session.execute(select(Source).where(Source.id == raw.source_id).options(selectinload(Source.policy)))
    ).scalar_one()
    if source.status != "active":
        raise Rejected(f"the source is {source.status}")
    result = extractor.extract(
        title=raw.title,
        description=raw.description,
        company=raw.company,
        location=raw.location,
        published_at=raw.published_at,
    )
    if result.status is not ExtractionStatus.COMPLETED or result.draft is None:
        raise Rejected(result.error or "nothing could be read from the posting")
    draft = result.draft
    score = float(scam.process(f"{draft.title}\n{draft.description}")["score"])
    employer = await _employer(session, draft.company)
    values = _values(draft, employer, source, score)
    sig = signature(draft.description or draft.title)

    known = (await session.execute(select(JobSource).where(JobSource.raw_posting_id == raw.id))).scalar_one_or_none()
    if known is not None:
        job = await locked_job(session, known.canonical_job_id)
        known.source_url = raw.url
        job.last_seen_at = raw.last_seen_at
        if known.is_canonical:
            await _rewrite(session, job, values, sig)
        return job

    twin = await find_duplicate(session, title=draft.title, employer=employer, city=draft.city, sig=sig)
    if twin is not None:
        twin.sources.append(_link(raw, source, canonical=not twin.sources))
        twin.source_count = len(twin.sources)
        twin.last_seen_at = raw.last_seen_at
        twin.version += 1
        reposted = twin.status == "closed" and twin.closed_reason != "scam"
        if reposted:
            twin.status, twin.closed_at, twin.closed_reason = "active", None, None
        if twin.status == "active" and twin.scam_score < SCAM_HIDDEN:
            job_updated(session, twin, ["sources"], source=SOURCE, reposted=reposted)
        return twin

    job = CanonicalJob(
        id=uuid.uuid4(),
        **values,
        signature=sig,
        published_at=draft.published_at or raw.fetched_at,
        first_seen_at=raw.fetched_at,
        last_seen_at=raw.last_seen_at,
        source_count=1,
        status="hidden" if score >= SCAM_HIDDEN else "active",
        version=1,
        sources=[_link(raw, source, canonical=True)],
    )
    session.add(job)
    await session.flush()
    if score >= SCAM_FLAGGED:
        await _review(session, job)
    if job.status == "active":
        job_indexed(session, job, source=SOURCE)
    return job


async def process_next(sessions: async_sessionmaker[AsyncSession]) -> bool:
    """One waiting posting in one transaction. ``False`` when nothing waits. Several workers may run at once."""
    async with sessions() as session:
        raw = (
            await session.execute(
                select(RawPosting)
                .where(RawPosting.status == "pending")
                .order_by(RawPosting.attempts, RawPosting.fetched_at)
                .limit(1)
                .with_for_update(skip_locked=True)
            )
        ).scalar_one_or_none()
        if raw is None:
            return False
        ident = raw.id
        try:
            await process(session, raw)
            raw.status, raw.processed_at, raw.error = "done", utcnow(), None
            await session.commit()
            return True
        except Exception as exc:  # noqa: BLE001 - one bad posting must not stop the others
            await session.rollback()
            logger.warning("posting %s was not normalised: %s", ident, exc)
            failure = exc
    async with sessions() as session:
        raw = await session.get(RawPosting, ident, with_for_update=True)
        if raw is not None:
            raw.attempts += 1
            raw.error = str(failure)[:500]
            if isinstance(failure, Rejected) or raw.attempts >= MAX_ATTEMPTS:
                raw.status = "failed"
            await session.commit()
    return True


async def drain(sessions: async_sessionmaker[AsyncSession]) -> int:
    done = 0
    while await process_next(sessions):
        done += 1
    return done
