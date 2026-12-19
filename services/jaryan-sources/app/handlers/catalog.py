"""The public list of sources, and the ones a person has claimed."""

import uuid

from fastapi import APIRouter
from jaryan_common.errors import Problem
from jaryan_common.matching import visible
from jaryan_common.models import CanonicalJob, JobSource, Source
from pydantic import BaseModel
from sqlalchemy import distinct, func, select

from app.handlers.deps import Db, Owner

router = APIRouter(prefix="/sources", tags=["Sources"])


class PublicSource(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    kind: str
    domain: str | None
    channel_handle: str | None
    claimed: bool
    active_jobs: int


class OwnSource(PublicSource):
    status: str


async def _with_counts(db: Db, *where: object) -> list[tuple[Source, int]]:
    counts = (
        select(JobSource.source_id, func.count(distinct(CanonicalJob.id)).label("jobs"))
        .join(CanonicalJob, CanonicalJob.id == JobSource.canonical_job_id)
        .where(*visible())
        .group_by(JobSource.source_id)
        .subquery()
    )
    rows = await db.execute(
        select(Source, func.coalesce(counts.c.jobs, 0))
        .outerjoin(counts, counts.c.source_id == Source.id)
        .where(*where)  # type: ignore[arg-type]
        .order_by(Source.name)
        .limit(500)
    )
    return [(source, jobs) for source, jobs in rows.all()]


def _fields(source: Source, jobs: int) -> dict[str, object]:
    return {
        "id": source.id,
        "slug": source.slug,
        "name": source.name,
        "kind": source.kind,
        "domain": source.domain,
        "channel_handle": source.channel_handle,
        "claimed": source.claimed_by is not None,
        "active_jobs": jobs,
        "status": source.status,
    }


@router.get("")
async def list_sources(db: Db) -> list[PublicSource]:
    return [PublicSource.model_validate(_fields(s, n)) for s, n in await _with_counts(db, Source.status == "active")]


@router.get("/mine")
async def my_sources(db: Db, me: Owner) -> list[OwnSource]:
    return [OwnSource.model_validate(_fields(s, n)) for s, n in await _with_counts(db, Source.claimed_by == me.sub)]


@router.get("/{slug}")
async def get_source(slug: str, db: Db) -> PublicSource:
    found = await _with_counts(db, Source.status == "active", Source.slug == slug)
    if not found:
        raise Problem(404, "source-not-found")
    return PublicSource.model_validate(_fields(*found[0]))
