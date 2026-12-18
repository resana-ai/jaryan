"""Taking postings away from canonical jobs, when a source removed them or withdrew altogether."""

import uuid
from collections.abc import Sequence

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from jaryan_common.clock import utcnow
from jaryan_common.models import SCAM_HIDDEN, CanonicalJob, JobSource, RawPosting
from jaryan_common.outbox import job_closed, job_updated


def close(session: AsyncSession, job: CanonicalJob, reason: str, *, source: str) -> None:
    """Close an open job and announce it. One that visitors never saw closes without an event."""
    public = job.status == "active" and job.scam_score < SCAM_HIDDEN
    if job.status == "active":
        job.status = "closed"
    job.closed_at, job.closed_reason = utcnow(), reason
    job.version += 1
    if public:
        job_closed(session, job, reason, source=source)


async def locked_job(session: AsyncSession, job_id: uuid.UUID) -> CanonicalJob:
    """The job as it is now, locked, with its sources loaded."""
    return (
        await session.execute(
            select(CanonicalJob)
            .where(CanonicalJob.id == job_id)
            .options(selectinload(CanonicalJob.sources))
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one()


async def withdraw(
    session: AsyncSession, postings: Sequence[uuid.UUID], reason: str, *, source: str, erase_text: bool = False
) -> int:
    """Detach raw postings from their jobs. A job left without any source is closed; the others stay open.

    With ``erase_text`` nothing the source wrote is kept either: a closed job keeps only its title and company, for
    the people who saved it, and a job that lives on is built again from another source's posting.
    """
    closed = 0
    rows = await session.execute(select(JobSource.canonical_job_id).where(JobSource.raw_posting_id.in_(postings)))
    gone = set(postings)
    for job_id in sorted(set(rows.scalars())):
        job = await locked_job(session, job_id)
        lost_canonical = any(s.is_canonical and s.raw_posting_id in gone for s in job.sources)
        job.sources = [s for s in job.sources if s.raw_posting_id not in gone]
        job.source_count = len(job.sources)
        if not job.sources:
            if job.status == "active":
                closed += 1
            close(session, job, reason, source=source)
            if erase_text:
                job.description, job.search_text, job.signature, job.location = None, "", None, None
            continue
        if lost_canonical:
            heir = min(job.sources, key=lambda s: s.first_seen_at)
            heir.is_canonical = True
            # the normalizer writes the job again from this one
            await session.execute(
                update(RawPosting).where(RawPosting.id == heir.raw_posting_id).values(status="pending")
            )
        job.version += 1
        if job.status == "active" and job.scam_score < SCAM_HIDDEN:
            job_updated(session, job, ["sources"], source=source)
    await session.flush()
    return closed
