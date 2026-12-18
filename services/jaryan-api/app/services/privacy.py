"""Everything Jaryan holds about one person: export and erasure, for the person and for Core's DSR."""

import json
from datetime import date, datetime
from typing import Any
from uuid import UUID

from jaryan_common.clock import iso
from jaryan_common.core_client import get_core_client
from jaryan_common.models import (
    Alert,
    AlertDelivery,
    CalendarFeed,
    CardFile,
    DismissedJob,
    FollowUp,
    HiddenAdvice,
    JobReport,
    OfferHandover,
    OutsideFact,
    Pipeline,
    Reminder,
    ReviewItem,
    SavedJob,
    SavedSearch,
    Source,
    SourceClaim,
    SourceOptOut,
    ToolCall,
    TrackerActivity,
    TrackerItem,
    User,
    UserIntegration,
    UserOrg,
    UserSettings,
)
from sqlalchemy import ColumnElement, delete, false, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

OWNED = {
    "settings": UserSettings,
    "organisations": UserOrg,
    "integrations": UserIntegration,
    "saved_jobs": SavedJob,
    "alerts": Alert,
    "alert_deliveries": AlertDelivery,
    "tracker_items": TrackerItem,
    "card_files": CardFile,
    "saved_searches": SavedSearch,
    "dismissed_jobs": DismissedJob,
    "follow_ups": FollowUp,
    "calendar_feeds": CalendarFeed,
    "hidden_advice": HiddenAdvice,
    "offer_handovers": OfferHandover,
    "pipelines": Pipeline,
    "tracker_activities": TrackerActivity,
    "reminders": Reminder,
    "outside_facts": OutsideFact,
    "reports": JobReport,
}
BY_CORE_ID = {"source_claims": SourceClaim, "source_opt_outs": SourceOptOut, "tool_calls": ToolCall}


def _plain(value: Any) -> Any:
    if isinstance(value, datetime):
        return iso(value)
    if isinstance(value, date):
        return value.isoformat()
    return str(value) if isinstance(value, UUID) else value


def _row(row: Any) -> dict[str, Any]:
    return {
        c.key: _plain(getattr(row, c.key))
        for c in row.__mapper__.column_attrs
        if c.key not in ("user_id", "token_hash")
    }


async def users_of(db: AsyncSession, subject: dict[str, Any]) -> list[User]:
    """The local rows of a DSR subject. Jaryan knows people by Core id; old rows may also hold an email or phone."""
    where: ColumnElement[bool] = false()
    if user_id := subject.get("user_id"):
        where = or_(where, User.core_user_id == str(user_id))
    if emails := [str(e).lower() for e in subject.get("emails") or [] if e]:
        where = or_(where, User.email.in_(emails))
    if phones := [str(p) for p in subject.get("phones") or [] if p]:
        where = or_(where, User.phone_number.in_(phones))
    return list((await db.execute(select(User).where(where))).scalars())


def _core_ids(users: list[User], subject: dict[str, Any]) -> list[str]:
    return sorted({str(i) for i in [subject.get("user_id"), *(u.core_user_id for u in users)] if i})


async def export(db: AsyncSession, subject: dict[str, Any]) -> dict[str, Any]:
    users = await users_of(db, subject)
    ids, core_ids = [u.id for u in users], _core_ids(users, subject)
    data: dict[str, Any] = {"account": [_row(u) for u in users]}
    for name, model in OWNED.items():
        rows = await db.execute(select(model).where(model.user_id.in_(ids)))  # type: ignore[attr-defined]
        data[name] = [_row(r) for r in rows.scalars()]
    for name, model in BY_CORE_ID.items():
        rows = await db.execute(select(model).where(model.core_user_id.in_(core_ids)))  # type: ignore[attr-defined]
        data[name] = [_row(r) for r in rows.scalars()]
    claimed = await db.execute(select(Source).where(Source.claimed_by.in_(core_ids)))
    data["claimed_sources"] = [
        {"slug": s.slug, "name": s.name, "claimed_at": iso(s.claimed_at)} for s in claimed.scalars()
    ]
    return data


def counts(data: dict[str, Any]) -> dict[str, int]:
    return {name: len(rows) for name, rows in data.items()}


def as_file(data: dict[str, Any]) -> bytes:
    return json.dumps(data, ensure_ascii=False, indent=2, default=str).encode()


def as_json(data: dict[str, Any]) -> dict[str, Any]:
    """The same with only the types that JSON has."""
    return dict(json.loads(json.dumps(data, default=str)))


async def erase(db: AsyncSession, subject: dict[str, Any]) -> dict[str, int]:
    """Delete everything the export lists, and say how many rows that was."""
    held = counts(await export(db, subject))
    users = await users_of(db, subject)
    ids, core_ids = [u.id for u in users], _core_ids(users, subject)
    # first the bytes in Core: when Core is away nothing is erased here either, and the whole is tried again
    for file_id in (await db.execute(select(CardFile.core_file_id).where(CardFile.user_id.in_(ids)))).scalars():
        await get_core_client().delete_file(file_id)
    # the report goes too: its text is the person's own, and it is not needed once they are gone
    await db.execute(delete(JobReport).where(JobReport.user_id.in_(ids)))
    for model in BY_CORE_ID.values():
        await db.execute(delete(model).where(model.core_user_id.in_(core_ids)))  # type: ignore[attr-defined]
    await db.execute(update(Source).where(Source.claimed_by.in_(core_ids)).values(claimed_by=None, claimed_at=None))
    # a member of staff: the decision stays, without who made it
    await db.execute(
        update(ReviewItem).where(ReviewItem.assigned_to.in_(core_ids)).values(assigned_to=None, assigned_at=None)
    )
    await db.execute(update(ReviewItem).where(ReviewItem.reviewed_by.in_(core_ids)).values(reviewed_by=None))
    await db.execute(delete(User).where(User.id.in_(ids)))  # the rest follows by foreign key
    return held
