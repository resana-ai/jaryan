import uuid
from typing import Literal

from jaryan_common.models import AlertDelivery, CanonicalJob, DismissedJob, SavedJob, User
from jaryan_common.outbox import about_person
from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

Status = Literal["open", "closed", "all"]
Reason = Literal["place", "pay", "level", "company", "other"]


async def save(
    db: AsyncSession, user: User, job: CanonicalJob, *, source_url: str | None = None, notes: str | None = None
) -> tuple[SavedJob, bool]:
    """The saved row and whether it is new. Saving twice keeps the first."""
    made = await db.scalar(
        insert(SavedJob)
        .values(user_id=user.id, job_id=job.id, source_url=source_url, notes=notes)
        .on_conflict_do_nothing(constraint="uq_user_job_saved")
        .returning(SavedJob.id)
    )
    row = (
        await db.execute(select(SavedJob).where(SavedJob.user_id == user.id, SavedJob.job_id == job.id))
    ).scalar_one()
    if made is not None:
        await undismiss(db, user, job.id)
        about_person(db, "jaryan.job.saved", user.core_user_id, job_id=str(job.id))
    return row, made is not None


async def dismiss(db: AsyncSession, user: User, job: CanonicalJob, reason: Reason | None) -> None:
    """Not for me: no more news of this posting, also not in a digest that still waits. A saved job is let go."""
    values = {"user_id": user.id, "job_id": job.id, "reason": reason}
    await db.execute(
        insert(DismissedJob)
        .values(**values)
        .on_conflict_do_update(constraint="uq_dismissed_job", set_={"reason": reason})
    )
    waiting = (AlertDelivery.user_id == user.id, AlertDelivery.job_id == job.id, AlertDelivery.status == "pending")
    await db.execute(delete(AlertDelivery).where(*waiting))
    await db.execute(delete(SavedJob).where(SavedJob.user_id == user.id, SavedJob.job_id == job.id))


async def undismiss(db: AsyncSession, user: User, job_id: uuid.UUID) -> None:
    await db.execute(delete(DismissedJob).where(DismissedJob.user_id == user.id, DismissedJob.job_id == job_id))


def _shown(user: User, status: Status) -> list[ColumnElement[bool]]:
    """A saved job that was hidden since is left out: its text must not be shown any more."""
    where = [SavedJob.user_id == user.id, CanonicalJob.status != "hidden"]
    if status != "all":
        where.append(CanonicalJob.status == ("active" if status == "open" else "closed"))
    return where


async def count(db: AsyncSession, user: User, *, status: Status = "all") -> int:
    query = select(func.count()).select_from(SavedJob).join(CanonicalJob, CanonicalJob.id == SavedJob.job_id)
    return await db.scalar(query.where(*_shown(user, status))) or 0


async def listing(
    db: AsyncSession, user: User, *, status: Status = "all", offset: int = 0, limit: int | None = None
) -> list[SavedJob]:
    query = (
        select(SavedJob)
        .join(CanonicalJob, CanonicalJob.id == SavedJob.job_id)
        .where(*_shown(user, status))
        .options(selectinload(SavedJob.job).selectinload(CanonicalJob.sources))
        .order_by(SavedJob.saved_at.desc(), SavedJob.id)
        .offset(offset)
        .limit(limit)
    )
    return list((await db.execute(query)).scalars())
