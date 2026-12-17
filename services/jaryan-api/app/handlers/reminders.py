"""Reminders of the signed-in person. The worker sends them through Core."""

from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, status
from jaryan_common.clock import to_utc, utcnow
from jaryan_common.errors import Problem
from jaryan_common.models import Reminder
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.core.deps import Db, Locale, TrackerReader, TrackerWriter, parse_id
from app.schemas.types import Utc
from app.services import people, tracker
from app.services.alerts import check_channels, check_timezone

router = APIRouter(prefix="/me/reminders", tags=["Reminders"])


class ReminderCreate(BaseModel):
    """``scheduled_at`` without an offset is read in ``timezone``."""

    tracker_item_id: str | None = None
    title: str | None = Field(default=None, max_length=255)
    message: str | None = Field(default=None, max_length=500)
    scheduled_at: datetime
    timezone: str = "Asia/Tehran"
    channel: str = "in_app"


class ReminderUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    message: str | None = Field(default=None, max_length=500)
    scheduled_at: datetime | None = None
    channel: str | None = None


class ReminderResponse(BaseModel):
    id: str
    tracker_item_id: str | None
    reminder_type: str
    title: str
    message: str | None
    scheduled_at: Utc
    timezone: str
    channel: str
    status: Literal["scheduled", "sent", "failed"]
    sent_at: Utc | None
    created_at: Utc


class ReminderList(BaseModel):
    items: list[ReminderResponse]
    total: int


def to_response(r: Reminder) -> ReminderResponse:
    return ReminderResponse(
        id=str(r.id),
        tracker_item_id=str(r.tracker_item_id) if r.tracker_item_id else None,
        reminder_type=r.reminder_type,
        title=r.title,
        message=r.message,
        scheduled_at=r.scheduled_at,
        timezone=r.timezone,
        channel=r.channel,
        status="sent" if r.sent_at else "failed" if r.failed_at else "scheduled",
        sent_at=r.sent_at,
        created_at=r.created_at,
    )


def _when(value: datetime, timezone: str) -> datetime:
    due = to_utc(value if value.tzinfo else value.replace(tzinfo=ZoneInfo(timezone)))
    if due <= utcnow():
        raise Problem(422, "invalid-time", "The time has already passed")
    return due


async def _own(db: Db, principal: TrackerReader, reminder_id: str) -> Reminder:
    user = await people.local_user(db, principal)
    row = (
        await db.execute(
            select(Reminder).where(
                Reminder.id == parse_id(reminder_id, "reminder-not-found"), Reminder.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise Problem(404, "reminder-not-found")
    return row


@router.get("", response_model=ReminderList)
async def list_reminders(db: Db, principal: TrackerReader, active_only: bool = True) -> ReminderList:
    user = await people.local_user(db, principal)
    query = select(Reminder).where(Reminder.user_id == user.id).order_by(Reminder.scheduled_at)
    if active_only:
        query = query.where(Reminder.sent_at.is_(None), Reminder.failed_at.is_(None))
    rows = (await db.execute(query.limit(500))).scalars().all()  # a plan allows far fewer active ones
    return ReminderList(items=[to_response(r) for r in rows], total=len(rows))


@router.post("", response_model=ReminderResponse, status_code=status.HTTP_201_CREATED)
async def create_reminder(body: ReminderCreate, db: Db, principal: TrackerWriter, locale: Locale) -> ReminderResponse:
    check_channels([body.channel])
    due = _when(body.scheduled_at, check_timezone(body.timezone))
    user = await people.local_user(db, principal, lock=True)
    settings = await people.settings_of(db, user)
    waiting = await db.scalar(
        select(func.count()).where(
            Reminder.user_id == user.id,
            Reminder.reminder_type == "custom",
            Reminder.sent_at.is_(None),
            Reminder.failed_at.is_(None),
        )
    )
    if (waiting or 0) >= settings.active_reminders_limit:
        raise Problem(403, "reminder-limit-reached", limit=settings.active_reminders_limit)
    card = None
    if body.tracker_item_id:
        card = await tracker.own(db, user, parse_id(body.tracker_item_id, "tracker-not-found"))
    default = "Reminder" if locale == "en" else "یادآوری"
    row = Reminder(
        user_id=user.id,
        tracker_item_id=card.id if card else None,
        reminder_type="custom",
        title=body.title or (f"{default}: {card.title}"[:255] if card else default),
        message=body.message,
        scheduled_at=due,
        timezone=body.timezone,
        channel=body.channel,
    )
    db.add(row)
    await db.flush()
    return to_response(row)


@router.get("/{reminder_id}", response_model=ReminderResponse)
async def get_reminder(reminder_id: str, db: Db, principal: TrackerReader) -> ReminderResponse:
    return to_response(await _own(db, principal, reminder_id))


@router.patch("/{reminder_id}", response_model=ReminderResponse)
async def update_reminder(reminder_id: str, body: ReminderUpdate, db: Db, principal: TrackerWriter) -> ReminderResponse:
    row = await _own(db, principal, reminder_id)
    if row.sent_at:
        raise Problem(409, "invalid-request", "This reminder was already sent")
    if body.channel is not None:
        row.channel = check_channels([body.channel])[0]
    if body.title is not None:
        row.title = body.title
    if "message" in body.model_fields_set:
        row.message = body.message
    if body.scheduled_at is not None:
        row.scheduled_at = _when(body.scheduled_at, row.timezone)
        row.failed_at, row.attempts, row.last_error = None, 0, None
    await db.flush()
    return to_response(row)


@router.delete("/{reminder_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_reminder(reminder_id: str, db: Db, principal: TrackerWriter) -> None:
    await db.delete(await _own(db, principal, reminder_id))
