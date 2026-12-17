"""Saved jobs of the signed-in person."""

from typing import Annotated

from fastapi import APIRouter, Query, status
from jaryan_common.errors import Problem
from jaryan_common.models import DismissedJob, SavedJob
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy import or_, select

from app.core.deps import Db, SavedReader, SavedWriter, parse_id
from app.schemas.jobs import JobCard
from app.schemas.types import Utc
from app.services import jobs, people
from app.services import saved as service

router = APIRouter(prefix="/me/saved", tags=["Saved"])


class SavedJobCreate(BaseModel):
    job_id: str
    source_url: HttpUrl | None = None
    notes: str | None = Field(default=None, max_length=2000)


class SavedJobResponse(BaseModel):
    id: str
    job_id: str
    saved_at: Utc
    source_url: str | None
    notes: str | None
    status: str  # active | closed
    job: JobCard


class SavedJobList(BaseModel):
    items: list[SavedJobResponse]
    total: int


def to_response(row: SavedJob) -> SavedJobResponse:
    return SavedJobResponse(
        id=str(row.id),
        job_id=str(row.job_id),
        saved_at=row.saved_at,
        source_url=row.source_url,
        notes=row.notes,
        status=row.job.status,
        job=jobs.card(row.job),
    )


@router.get("", response_model=SavedJobList)
async def list_saved(
    db: Db,
    principal: SavedReader,
    status: service.Status = "all",
    limit: Annotated[int, Query(ge=1, le=200)] = 200,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SavedJobList:
    user = await people.local_user(db, principal)
    rows = await service.listing(db, user, status=status, limit=limit, offset=offset)
    total = await service.count(db, user, status=status)
    return SavedJobList(items=[to_response(r) for r in rows], total=total)


@router.post("", response_model=SavedJobResponse, status_code=status.HTTP_201_CREATED)
async def save_job(body: SavedJobCreate, db: Db, principal: SavedWriter) -> SavedJobResponse:
    job = await jobs.get_visible(db, parse_id(body.job_id, "job-not-found"))
    row, new = await service.save(
        db,
        await people.local_user(db, principal),
        job,
        source_url=str(body.source_url) if body.source_url else None,
        notes=body.notes,
    )
    if not new:
        raise Problem(409, "already-saved", id=str(row.id))
    row.job = job
    return to_response(row)


class Dismissal(BaseModel):
    reason: service.Reason | None = None


class Dismissed(BaseModel):
    job_ids: list[str]


@router.get("/dismissed", response_model=Dismissed)
async def list_dismissed(db: Db, principal: SavedReader) -> Dismissed:
    user = await people.local_user(db, principal)
    rows = await db.execute(
        select(DismissedJob.job_id)
        .where(DismissedJob.user_id == user.id)
        .order_by(DismissedJob.created_at.desc())
        .limit(1000)
    )
    return Dismissed(job_ids=[str(job_id) for job_id in rows.scalars()])


@router.put("/dismissed/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def dismiss_job(job_id: str, body: Dismissal, db: Db, principal: SavedWriter) -> None:
    """Not for me: no alert brings this posting again."""
    job = await jobs.get_visible(db, parse_id(job_id, "job-not-found"))
    await service.dismiss(db, await people.local_user(db, principal), job, body.reason)


@router.delete("/dismissed/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def undismiss_job(job_id: str, db: Db, principal: SavedWriter) -> None:
    await service.undismiss(db, await people.local_user(db, principal), parse_id(job_id, "job-not-found"))


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def unsave_job(job_id: str, db: Db, principal: SavedWriter) -> None:
    """``job_id`` is the job, or the id of the saved entry."""
    ident = parse_id(job_id, "saved-not-found")
    user = await people.local_user(db, principal)
    row = (
        await db.execute(
            select(SavedJob).where(SavedJob.user_id == user.id, or_(SavedJob.job_id == ident, SavedJob.id == ident))
        )
    ).scalar_one_or_none()
    if row is None:
        raise Problem(404, "saved-not-found")
    await db.delete(row)
