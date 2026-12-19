"""Leaving Jaryan. Only the verified owner of a source can withdraw it here; staff have their own route."""

import uuid
from typing import Literal

from fastapi import APIRouter
from jaryan_common.errors import Problem
from jaryan_common.models import Source, SourceOptOut
from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy import select

from app.handlers.deps import Db, Owner, find_source
from app.optout import erase_snapshots, opt_out

router = APIRouter(prefix="/sources", tags=["Opt-out"])


class OptOutRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=2000)


class OptOutResponse(BaseModel):
    request_id: uuid.UUID
    source_id: uuid.UUID
    status: Literal["completed"] = "completed"
    jobs_closed: int
    completed_at: AwareDatetime


def view(record: SourceOptOut) -> OptOutResponse:
    return OptOutResponse.model_validate(
        {
            "request_id": record.id,
            "source_id": record.source_id,
            "jobs_closed": record.jobs_closed,
            "completed_at": f"{record.completed_at.isoformat()}Z",
        }
    )


async def _own(db: Db, source_id: str, person: str, *, lock: bool = False) -> Source:
    source = await find_source(db, source_id, lock=lock)
    if source.claimed_by != person:
        raise Problem(404, "source-not-found")
    return source


@router.post("/{source_id}/opt-out")
async def request_opt_out(source_id: str, body: OptOutRequest, db: Db, me: Owner) -> OptOutResponse:
    """Withdraw a source. Its jobs close and its texts are deleted before this answers."""
    source = await _own(db, source_id, me.sub, lock=True)
    if source.status == "opted_out":
        raise Problem(409, "source-opted-out")
    record = await opt_out(db, source, by=me.sub, reason=body.reason)
    slug = source.slug
    await db.commit()
    await erase_snapshots(slug)
    return view(record)


@router.get("/{source_id}/opt-out/status")
async def opt_out_status(source_id: str, db: Db, me: Owner) -> OptOutResponse:
    source = await _own(db, source_id, me.sub)
    record = (
        await db.execute(
            select(SourceOptOut)
            .where(SourceOptOut.source_id == source.id)
            .order_by(SourceOptOut.completed_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if record is None:
        raise Problem(404, "not-found")
    return view(record)
