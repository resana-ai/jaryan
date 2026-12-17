"""An offer on its way to Separ. The link holds only an id; the terms are read by the same person's own token."""

import uuid
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, status
from jaryan_common.clock import utcnow
from jaryan_common.errors import Problem
from jaryan_common.models import CanonicalJob, OfferHandover, OutsideFact, TrackerItem
from pydantic import BaseModel
from sqlalchemy import delete, select

from app.core.deps import Db, TrackerReader, TrackerWriter, parse_id
from app.schemas.types import Utc
from app.services import people, tracker

router = APIRouter(tags=["Tracker"])
LIFE = timedelta(minutes=15)


class Offer(BaseModel):
    """Only what the posting and the employer's step say. The amounts of an offer are not known to Jaryan: null."""

    title: str
    company: str | None
    job_title: str | None
    city: str | None
    monthly_gross_irr: int | None = None
    weekly_hours: int | None = None
    contract_months: int | None = None
    probation_months: int | None = None
    leave_days: int | None = None
    remote_days: int | None = None
    starts_on: date | None = None
    notice_days: int | None = None
    benefits: list[str] | None = None
    answer_by: date | None


class Handover(BaseModel):
    id: str
    product: Literal["jaryan"] = "jaryan"
    user_id: str
    expires_at: Utc
    offer: Offer


async def _offer(db: Db, row: OfferHandover) -> Offer:
    card = await db.get_one(TrackerItem, row.tracker_item_id)
    job = await db.get(CanonicalJob, card.job_id) if card.job_id else None
    until = await db.scalar(
        select(OutsideFact.starts_at).where(
            OutsideFact.tracker_item_id == card.id, OutsideFact.product == "core", OutsideFact.state == "offer"
        )
    )
    title = f"{card.title} - {card.company_name}" if card.company_name else card.title
    return Offer(
        title=title[:200],
        company=card.company_name[:120] if card.company_name else None,  # Separ takes no longer names
        job_title=card.title[:120],
        city=job.location_city if job else None,
        answer_by=until.date() if until else None,
    )


async def _view(db: Db, row: OfferHandover, core_user_id: str) -> Handover:
    return Handover(id=str(row.id), user_id=core_user_id, expires_at=row.expires_at, offer=await _offer(db, row))


@router.post("/me/tracker/{item_id}/offer-handover", response_model=Handover, status_code=status.HTTP_201_CREATED)
async def make_handover(item_id: str, db: Db, principal: TrackerWriter) -> Handover:
    user = await people.local_user(db, principal)
    card = await tracker.own(db, user, parse_id(item_id, "tracker-not-found"))
    if card.stage != "offer":
        raise Problem(422, "invalid-request", "This card is not at the offer stage")
    await db.execute(delete(OfferHandover).where(OfferHandover.expires_at < utcnow()))
    row = OfferHandover(id=uuid.uuid4(), user_id=user.id, tracker_item_id=card.id, expires_at=utcnow() + LIFE)
    db.add(row)
    await db.flush()
    return await _view(db, row, principal.sub)


@router.get("/offer-handovers/{handover_id}", response_model=Handover)
async def read_handover(handover_id: str, db: Db, principal: TrackerReader) -> Handover:
    """For Separ, with the person's token exchanged for Jaryan. Anybody else gets the answer of an unknown id."""
    user = await people.local_user(db, principal)
    row = await db.get(OfferHandover, parse_id(handover_id, "handover-not-found"))
    if row is None or row.user_id != user.id or row.expires_at < utcnow():
        raise Problem(404, "handover-not-found")
    return await _view(db, row, principal.sub)
