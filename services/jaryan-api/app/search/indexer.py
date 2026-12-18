"""Keeps the OpenSearch index equal to the database. Runs in the worker, only when ``OPENSEARCH_URL`` is set."""

from typing import Any

from jaryan_common.models import CanonicalJob
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.search.init_index import JOBS_INDEX_NAME


def document(job: CanonicalJob) -> dict[str, Any]:
    return {
        "id": str(job.id),
        "title": job.title,
        "company": job.company,
        "description": job.description,
        "location": job.location,
        "location_city": job.location_city,
        "is_remote": job.is_remote,
        "remote_mode": job.remote_mode,
        "employment_type": job.employment_type,
        "seniority_level": job.seniority_level,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "salary_currency": job.salary_currency,
        "skills": job.skills or [],
        "published_at": f"{job.published_at.isoformat()}Z",
        "first_seen_at": f"{job.first_seen_at.isoformat()}Z",
        "scam_score": job.scam_score,
        "quality_tier": job.quality_tier,
        "source_count": job.source_count,
        "status": job.status,
        "sources": [
            {
                "id": str(s.id),
                "source_slug": s.source_slug,
                "source_name": s.source_name,
                "source_url": s.source_url,
                "is_canonical": s.is_canonical,
            }
            for s in job.sources
        ],
    }


async def index_changed(db: AsyncSession, client: Any, *, batch: int = 100) -> int:
    """Index every job whose version moved since it was last indexed, hidden and closed ones included."""
    rows = await db.execute(
        select(CanonicalJob)
        .where(CanonicalJob.search_indexed_version < CanonicalJob.version)
        .options(selectinload(CanonicalJob.sources))
        .order_by(CanonicalJob.id)
        .limit(batch)
    )
    jobs = list(rows.scalars())
    for job in jobs:
        await client.index_document(JOBS_INDEX_NAME, str(job.id), document(job))
        await db.execute(
            update(CanonicalJob)
            .where(CanonicalJob.id == job.id)
            .values(search_indexed_version=job.version, updated_at=CanonicalJob.updated_at)
        )
    await db.commit()
    return len(jobs)
