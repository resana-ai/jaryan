"""What to do next, by rules over the person's own rows. No model takes part, and nobody is scored."""

import uuid
from datetime import datetime, time, timedelta
from typing import Literal

from fastapi import APIRouter, status
from jaryan_common.clock import utcnow
from jaryan_common.models import (
    Alert,
    CanonicalJob,
    HiddenAdvice,
    OutsideFact,
    SavedJob,
    SavedSearch,
    TrackerItem,
)
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.background.follow_ups import OLD, SILENCE
from app.core.deps import Db, TrackerReader, TrackerWriter, parse_id
from app.schemas.types import Utc
from app.services import people

router = APIRouter(prefix="/me/advice", tags=["Tracker"])
MOST = 4
SOON = timedelta(days=4)
# in this order: what cannot wait comes first
Kind = Literal[
    "interview_soon", "offer_answer", "step_overdue", "interview_passed", "no_answer", "saved_waits", "search_alert"
]


class Advice(BaseModel):
    key: str
    kind: Kind
    title: str  # the opening or search it is about
    at: Utc | None  # the date behind it
    card_id: str | None = None
    job_id: str | None = None


class Hide(BaseModel):
    key: str = Field(max_length=120)


def for_card(card: TrackerItem, now: datetime, practised: datetime | None) -> tuple[Kind, datetime] | None:
    """The one thing that matters most for this card, with the date that says so."""
    interview, step = card.interview_at, card.next_action_at
    if card.stage in ("rejected", "withdrawn"):
        return None
    if interview and now < interview <= now + SOON and (practised is None or practised < interview - 2 * SOON):
        return "interview_soon", interview
    if card.stage == "offer" and step and now < step <= now + SOON:
        return "offer_answer", step
    if step and step <= now:
        return "step_overdue", step
    if card.stage == "interview" and interview and interview < now - timedelta(days=1):
        return "interview_passed", interview
    if card.stage == "applied" and card.applied_at and interview is None and step is None:
        applied = datetime.combine(card.applied_at, time())
        if applied + SILENCE <= now < applied + 2 * OLD:
            return "no_answer", applied
    return None


@router.get("", response_model=list[Advice])
async def advice(db: Db, principal: TrackerReader, card_id: str | None = None) -> list[Advice]:
    """Up to four steps, the most pressing first; with ``card_id`` only the step of that card."""
    user = await people.local_user(db, principal)
    now = utcnow()
    query = select(TrackerItem).where(TrackerItem.user_id == user.id, TrackerItem.archived_at.is_(None))
    if card_id:
        query = query.where(TrackerItem.id == parse_id(card_id, "tracker-not-found"))
    cards = list((await db.execute(query.order_by(TrackerItem.updated_at.desc()).limit(1000))).scalars())
    practised = await db.scalar(
        select(func.max(OutsideFact.happened_at)).where(OutsideFact.user_id == user.id, OutsideFact.product == "sohbat")
    )
    found = []
    for card in cards:
        if step := for_card(card, now, practised):
            kind, at = step
            key = f"{kind}:{card.id}:{at:%Y%m%d%H%M}"
            found.append(Advice(key=key, kind=kind, title=card.title, at=at, card_id=str(card.id)))
    if not card_id:
        found += await _elsewhere(db, user.id, now, {card.job_id for card in cards})
    hidden = set((await db.execute(select(HiddenAdvice.key).where(HiddenAdvice.user_id == user.id))).scalars())
    order = list(Kind.__args__)
    left = [item for item in found if item.key not in hidden]
    return sorted(left, key=lambda item: (order.index(item.kind), item.at is None, item.at))[:MOST]


async def _elsewhere(db: Db, user_id: uuid.UUID, now: datetime, tracked: set[uuid.UUID | None]) -> list[Advice]:
    rows = await db.execute(
        select(SavedJob.job_id, SavedJob.saved_at, CanonicalJob.title)
        .join(CanonicalJob, CanonicalJob.id == SavedJob.job_id)
        .where(
            SavedJob.user_id == user_id, CanonicalJob.status == "active", SavedJob.saved_at <= now - timedelta(days=5)
        )
        .order_by(SavedJob.saved_at)
        .limit(500)
    )
    waiting = next((row for row in rows if row.job_id not in tracked), None)
    found = []
    if waiting:
        found.append(
            Advice(
                key=f"saved_waits:{waiting.job_id}",
                kind="saved_waits",
                title=waiting.title,
                at=waiting.saved_at,
                job_id=str(waiting.job_id),
            )
        )
    alerts = await db.scalar(select(func.count()).select_from(Alert).where(Alert.user_id == user_id))
    search = await db.scalar(
        select(SavedSearch).where(SavedSearch.user_id == user_id).order_by(SavedSearch.created_at.desc()).limit(1)
    )
    if search and not alerts:
        found.append(Advice(key=f"search_alert:{search.id}", kind="search_alert", title=search.name, at=None))
    return found


@router.post("/hidden", status_code=status.HTTP_204_NO_CONTENT)
async def hide(body: Hide, db: Db, principal: TrackerWriter) -> None:
    """Not useful: this advice does not come back for the same record and date."""
    user = await people.local_user(db, principal)
    values = {"id": uuid.uuid4(), "user_id": user.id, "key": body.key}
    await db.execute(insert(HiddenAdvice).values(**values).on_conflict_do_nothing(constraint="uq_hidden_advice"))
