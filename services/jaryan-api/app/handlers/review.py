"""Staff only: Core gives ``jaryan.ops:*`` to Resana staff and to nobody else."""

from typing import Annotated, Literal

from fastapi import APIRouter, Query
from jaryan_common.models import CanonicalJob, JobSource, RawPosting, Source
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.core.deps import Db, OpsReader, OpsWriter, parse_id
from app.schemas.base import PaginatedResponse
from app.schemas.review import ReviewQueueItem, ReviewStats
from app.schemas.types import Utc
from app.services import review as service

router = APIRouter(tags=["Review"])


@router.get("/review/queue", response_model=PaginatedResponse[ReviewQueueItem])
async def get_queue(
    db: Db,
    principal: OpsReader,
    urgency: Annotated[list[Literal["low", "medium", "high", "critical"]] | None, Query()] = None,
    reason: str | None = None,
    status: Literal["pending", "in_review", "need_info", "escalated"] | None = None,
    assigned_to_me: bool = False,
    unassigned: bool = False,
    sort_by: Literal["priority_score", "reports_count", "created_at", "job_published_at"] = "priority_score",
    sort_order: Literal["asc", "desc"] = "desc",
    page: Annotated[int, Query(ge=1)] = 1,
    per_page: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PaginatedResponse[ReviewQueueItem]:
    items = [
        i
        for i in await service.queue(db)
        if (not urgency or i.urgency_level in urgency)
        and (not reason or reason in i.report_reasons)
        and (not status or i.current_status == status)
        and (not assigned_to_me or i.assigned_to == principal.sub)
        and (not unassigned or i.assigned_to is None)
    ]
    items.sort(key=lambda i: (getattr(i, sort_by), i.review_id), reverse=sort_order == "desc")
    start = (page - 1) * per_page
    return PaginatedResponse[ReviewQueueItem](
        items=items[start : start + per_page],
        total=len(items),
        page=page,
        per_page=per_page,
        pages=(len(items) + per_page - 1) // per_page,
    )


@router.get("/review/stats", response_model=ReviewStats)
async def get_stats(db: Db, principal: OpsReader) -> ReviewStats:
    return await service.stats(db, principal.sub)


@router.get("/review/queue/{job_id}", response_model=ReviewQueueItem)
async def get_item(job_id: str, db: Db, _: OpsReader) -> ReviewQueueItem:
    return await service.one(db, parse_id(job_id, "nothing-to-review"))


class AssignIn(BaseModel):
    take_over: bool = False


@router.post("/review/queue/{job_id}/assign", response_model=ReviewQueueItem)
async def assign(job_id: str, db: Db, principal: OpsWriter, body: AssignIn | None = None) -> ReviewQueueItem:
    """Take the item yourself. ``take_over`` takes it from a colleague."""
    return await service.assign(
        db, parse_id(job_id, "nothing-to-review"), staff=principal.sub, take_over=bool(body and body.take_over)
    )


class DecisionIn(BaseModel):
    action: service.Action
    reason: str = Field(min_length=5, max_length=1000)
    escalation_notes: str | None = Field(default=None, max_length=2000)


class DecisionOut(BaseModel):
    job_id: str
    action: str
    review_status: str
    job_status: str


@router.post("/review/queue/{job_id}/decision", response_model=DecisionOut)
async def decide(job_id: str, body: DecisionIn, db: Db, principal: OpsWriter) -> DecisionOut:
    ident = parse_id(job_id, "nothing-to-review")
    item = await service.decide(
        db,
        ident,
        staff=principal.sub,
        action=body.action,
        reason=body.reason,
        escalation_notes=body.escalation_notes,
    )
    return DecisionOut(job_id=str(ident), action=body.action, review_status=item.status, job_status=item.job.status)


class SourceStats(BaseModel):
    id: str
    slug: str
    name: str
    kind: str
    status: str
    claimed: bool
    active_jobs: int
    waiting_postings: int
    failed_postings: int
    last_fetched_at: Utc | None
    last_error: str | None


@router.get("/sources/stats", response_model=list[SourceStats])
async def source_stats(db: Db, _: OpsReader) -> list[SourceStats]:
    jobs = await db.execute(
        select(JobSource.source_id, func.count(func.distinct(CanonicalJob.id)))
        .join(CanonicalJob, CanonicalJob.id == JobSource.canonical_job_id)
        .where(CanonicalJob.status == "active")
        .group_by(JobSource.source_id)
    )
    active = {source_id: count for source_id, count in jobs}
    raw = await db.execute(
        select(RawPosting.source_id, RawPosting.status, func.count()).group_by(RawPosting.source_id, RawPosting.status)
    )
    waiting = {(source_id, state): count for source_id, state, count in raw}
    sources = await db.execute(select(Source).order_by(Source.name))
    return [
        SourceStats(
            id=str(s.id),
            slug=s.slug,
            name=s.name,
            kind=s.kind,
            status=s.status,
            claimed=s.claimed_by is not None,
            active_jobs=active.get(s.id, 0),
            waiting_postings=waiting.get((s.id, "pending"), 0),
            failed_postings=waiting.get((s.id, "failed"), 0),
            last_fetched_at=s.last_fetched_at,
            last_error=s.last_error,
        )
        for s in sources.scalars()
    ]
