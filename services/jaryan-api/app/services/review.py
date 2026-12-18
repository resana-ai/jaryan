"""The staff review queue: reported jobs, and jobs whose scam score needs a person."""

import uuid
from datetime import timedelta
from typing import Literal

from jaryan_common.clock import utcnow
from jaryan_common.errors import Problem
from jaryan_common.models import SCAM_HIDDEN, CanonicalJob, JobReport, ReviewItem
from jaryan_common.outbox import QUALITY, job_closed, job_indexed
from sqlalchemy import Select, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.schemas.review import ReportDetails, ReviewQueueItem, ReviewStats

SOURCE = "jaryan-api"
Action = Literal["approve", "reject_close", "reject_hide", "need_info", "escalate"]
SEVERITY = {"scam": 20, "discriminatory": 18, "wrong_info": 10, "duplicate": 8, "closed": 5, "wrong_merge": 3}


async def open_item(db: AsyncSession, job_id: uuid.UUID, *, origin: str) -> None:
    """Put a job in the queue. Nothing happens when it is already there."""
    await db.execute(
        insert(ReviewItem)
        .values(job_id=job_id, origin=origin, status="pending")
        .on_conflict_do_nothing(index_elements=["job_id"], index_where=ReviewItem.status != "resolved")
    )


def priority(
    *, reports: int, reporters: int, scam_score: float, quality_tier: int, hours: float, reasons: list[str]
) -> tuple[float, str]:
    score = (
        min(reports * 8, 40)
        + min(reporters * 5, 25)
        + scam_score * 30
        + (4 - quality_tier) * 5
        + min(hours / 24 * 10, 25)
        + max((SEVERITY.get(r, 0) for r in reasons), default=0)
    )
    return score, "critical" if score >= 80 else "high" if score >= 60 else "medium" if score >= 30 else "low"


def view(item: ReviewItem, job: CanonicalJob) -> ReviewQueueItem:
    pending = sorted((r for r in job.reports if r.status == "pending"), key=lambda r: r.created_at)
    reasons = sorted({r.reason for r in pending})
    reporters = len({r.user_id for r in pending if r.user_id})
    score, urgency = priority(
        reports=len(pending),
        reporters=reporters,
        scam_score=job.scam_score,
        quality_tier=job.quality_tier,
        hours=(utcnow() - item.created_at).total_seconds() / 3600,
        reasons=reasons,
    )
    return ReviewQueueItem(
        review_id=str(item.id),
        job_id=str(job.id),
        job_title=job.title,
        job_company=job.company,
        job_location=job.location_city or job.location,
        job_description=job.description,
        job_status=job.status,
        job_published_at=job.published_at,
        job_scam_score=job.scam_score,
        job_quality_tier=QUALITY[job.quality_tier],
        job_source_count=len(job.sources),
        job_source_urls=[s.source_url for s in job.sources],
        origin=item.origin,
        reports_count=len(pending),
        unique_reporters=reporters,
        first_report_at=pending[0].created_at if pending else None,
        latest_report_at=pending[-1].created_at if pending else None,
        report_reasons=reasons,
        reports=[
            ReportDetails(id=str(r.id), reason=r.reason, description=r.description, created_at=r.created_at)
            for r in pending
        ],
        priority_score=round(score, 2),
        urgency_level=urgency,
        current_status=item.status,
        assigned_to=item.assigned_to,
        assigned_at=item.assigned_at,
        notes=item.reason,
        escalation_notes=item.escalation_notes,
        created_at=item.created_at,
    )


def _open_items() -> Select[tuple[ReviewItem]]:
    return (
        select(ReviewItem)
        .where(ReviewItem.status != "resolved")
        .options(
            selectinload(ReviewItem.job).selectinload(CanonicalJob.reports),
            selectinload(ReviewItem.job).selectinload(CanonicalJob.sources),
        )
    )


async def queue(db: AsyncSession) -> list[ReviewQueueItem]:
    rows = await db.execute(_open_items())
    return [view(item, item.job) for item in rows.scalars()]


async def _open_for(db: AsyncSession, job_id: uuid.UUID, *, lock: bool = False) -> ReviewItem:
    query = _open_items().where(ReviewItem.job_id == job_id)
    item = (await db.execute(query.with_for_update() if lock else query)).scalar_one_or_none()
    if item is None:
        raise Problem(404, "nothing-to-review")
    return item


async def one(db: AsyncSession, job_id: uuid.UUID) -> ReviewQueueItem:
    item = await _open_for(db, job_id)
    return view(item, item.job)


async def assign(db: AsyncSession, job_id: uuid.UUID, *, staff: str, take_over: bool) -> ReviewQueueItem:
    """Staff take an item themselves; the assignee is always the caller, never a name in the request."""
    item = await _open_for(db, job_id, lock=True)
    if item.assigned_to not in (None, staff) and not take_over:
        raise Problem(409, "assigned-to-another", assigned_to=item.assigned_to)
    item.assigned_to, item.assigned_at = staff, utcnow()
    if item.status == "pending":
        item.status = "in_review"
    await db.flush()
    return view(item, item.job)


async def decide(
    db: AsyncSession, job_id: uuid.UUID, *, staff: str, action: Action, reason: str, escalation_notes: str | None
) -> ReviewItem:
    item = await _open_for(db, job_id, lock=True)
    if item.assigned_to not in (None, staff):
        raise Problem(409, "assigned-to-another", assigned_to=item.assigned_to)
    job = (
        await db.execute(
            select(CanonicalJob)
            .where(CanonicalJob.id == job_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one()
    now = utcnow()
    item.decision, item.reason, item.reviewed_by, item.reviewed_at = action, reason, staff, now
    if action == "need_info":
        item.status = "need_info"
        return item
    if action == "escalate":
        # back to everybody, so that another member of staff can take it
        item.status, item.escalation_notes = "escalated", escalation_notes
        item.assigned_to = item.assigned_at = None
        return item

    pending = (
        (await db.execute(select(JobReport).where(JobReport.job_id == job_id, JobReport.status == "pending")))
        .scalars()
        .all()
    )
    reasons = {r.reason for r in pending}
    for report in pending:
        report.status = "rejected" if action == "approve" else "approved"
    item.status = "resolved"
    was_public = job.status == "active" and job.scam_score < SCAM_HIDDEN
    if action == "approve":
        if job.status != "closed" and not was_public:
            job.status, job.scam_score, job.alerts_checked_at = "active", 0.0, None
            job.version += 1
            job_indexed(db, job, source=SOURCE)
        elif job.scam_score:
            job.scam_score = 0.0
            job.version += 1
        return item
    why = "scam" if action == "reject_hide" or "scam" in reasons else "filled"
    if action == "reject_hide":
        job.status, job.scam_score = "hidden", max(job.scam_score, SCAM_HIDDEN)
    else:
        job.status = "closed"
    job.closed_at, job.closed_reason = now, why
    job.version += 1
    if was_public:
        job_closed(db, job, why, source=SOURCE)
    return item


async def stats(db: AsyncSession, staff: str) -> ReviewStats:
    items = await queue(db)
    levels = [i.urgency_level for i in items]
    now = utcnow()

    async def resolved_since(since: timedelta) -> int:
        return (
            await db.scalar(
                select(func.count())
                .select_from(ReviewItem)
                .where(ReviewItem.status == "resolved", ReviewItem.reviewed_at >= now - since)
            )
        ) or 0

    seconds = await db.scalar(
        select(func.avg(func.extract("epoch", ReviewItem.reviewed_at - ReviewItem.created_at))).where(
            ReviewItem.status == "resolved", ReviewItem.reviewed_at >= now - timedelta(days=30)
        )
    )
    return ReviewStats(
        total_pending=len(items),
        assigned_to_me=sum(1 for i in items if i.assigned_to == staff),
        critical_urgency=levels.count("critical"),
        high_urgency=levels.count("high"),
        medium_urgency=levels.count("medium"),
        low_urgency=levels.count("low"),
        avg_resolution_time_hours=round(float(seconds) / 3600, 2) if seconds is not None else None,
        daily_reviews_completed=await resolved_since(timedelta(days=1)),
        weekly_reviews_completed=await resolved_since(timedelta(days=7)),
    )
