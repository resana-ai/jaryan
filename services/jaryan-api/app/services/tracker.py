"""Application cards of one person. Stages are their private notes: nothing here acts outside Jaryan."""

import uuid
from datetime import UTC, date
from typing import Any
from zoneinfo import ZoneInfo

from jaryan_common.clock import utcnow
from jaryan_common.errors import Problem
from jaryan_common.models import CanonicalJob, TrackerActivity, TrackerItem, User, UserSettings
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import people, pipeline, reminders

# events move a card forwards along this order and never back
ORDER = {"saved": 0, "applied": 1, "interview": 2, "offer": 3, "rejected": 4, "withdrawn": 4}
CORE_STAGE = {
    "submitted": "applied",
    "viewed": "applied",
    "in_review": "applied",
    "interview": "interview",
    "offer": "offer",
    "hired": "offer",
    "rejected": "rejected",
    "withdrawn": "withdrawn",
}


async def _application_day(db: AsyncSession, user_id: uuid.UUID) -> date:
    """Only the date is stored, so use the person's calendar before discarding the time."""
    zone = await db.scalar(select(UserSettings.timezone).where(UserSettings.user_id == user_id))
    return utcnow().replace(tzinfo=UTC).astimezone(ZoneInfo(zone or "Asia/Tehran")).date()


async def active_count(db: AsyncSession, user_id: uuid.UUID) -> int:
    return (
        await db.scalar(select(func.count()).where(TrackerItem.user_id == user_id, TrackerItem.archived_at.is_(None)))
    ) or 0


async def check_room(db: AsyncSession, user: User) -> None:
    """Call with the user row locked."""
    limit = (await people.limits_of(db, user)).tracker_cards_limit
    if limit is not None and await active_count(db, user.id) >= limit:
        raise Problem(403, "tracker-limit-reached", limit=limit)


async def read_only_ids(db: AsyncSession, user: User) -> set[uuid.UUID]:
    """After a downgrade nothing is deleted: the newest cards beyond the limit can be read but not changed."""
    limit = (await people.settings_of(db, user)).tracker_cards_limit
    if limit is None:
        return set()
    rows = await db.execute(
        select(TrackerItem.id)
        .where(TrackerItem.user_id == user.id, TrackerItem.archived_at.is_(None))
        .order_by(TrackerItem.created_at, TrackerItem.id)
        .offset(limit)
    )
    return set(rows.scalars())


async def own(db: AsyncSession, user: User, item_id: uuid.UUID, *, lock: bool = False) -> TrackerItem:
    query = select(TrackerItem).where(TrackerItem.id == item_id, TrackerItem.user_id == user.id)
    item = (await db.execute(query.with_for_update() if lock else query)).scalar_one_or_none()
    if item is None:
        raise Problem(404, "tracker-not-found")
    return item


async def find(db: AsyncSession, user: User, *, job_id: uuid.UUID | None, url: str | None) -> TrackerItem | None:
    query = select(TrackerItem).where(TrackerItem.user_id == user.id, TrackerItem.archived_at.is_(None))
    if job_id is not None:
        query = query.where(TrackerItem.job_id == job_id)
    elif url:
        query = query.where(TrackerItem.external_url == url)
    else:
        return None
    return (await db.execute(query.limit(1))).scalar_one_or_none()


async def create(
    db: AsyncSession, user: User, *, job: CanonicalJob | None, values: dict[str, Any], origin: str, locale: str
) -> TrackerItem:
    """``user`` must be locked. The title and company of a Jaryan job come from the job itself."""
    if await find(db, user, job_id=job.id if job else None, url=values.get("external_url")):
        raise Problem(409, "already-tracked")
    await check_room(db, user)
    values = {k: v for k, v in values.items() if v is not None}
    if job is not None:
        values["title"], values["company_name"] = job.title, job.company
    if not values.get("title"):
        raise Problem(422, "invalid-request", "title is needed for an opening that is not in Jaryan")
    await pipeline.settle(db, user.id, values)
    if values.get("stage") == "applied" and not values.get("applied_at"):
        values["applied_at"] = await _application_day(db, user.id)
    item = TrackerItem(
        user_id=user.id,
        job_id=job.id if job else None,
        origin=origin,
        version=1,
        stage_set_by_user=values.get("stage", "saved") != "saved",
        **values,
    )
    db.add(item)
    await db.flush()
    log(db, item, "created", to=item.stage, actor=origin)
    if item.interview_at:
        await reminders.reschedule_interview(db, item, locale)
    return item


def log(
    db: AsyncSession,
    item: TrackerItem,
    kind: str,
    *,
    was: str | None = None,
    to: str | None = None,
    actor: str,
    lane: str | None = None,
) -> None:
    """``lane`` is the person's own name for the stage, as it was then."""
    db.add(
        TrackerActivity(
            tracker_item_id=item.id,
            user_id=item.user_id,
            activity_type=kind,
            from_stage=was,
            to_stage=to,
            field_changed="actor",
            new_value=actor,
            old_value=lane,
        )
    )


async def change(
    db: AsyncSession, user: User, item: TrackerItem, changes: dict[str, Any], *, actor: str, locale: str
) -> None:
    """``item`` must be locked."""
    if item.id in await read_only_ids(db, user):
        raise Problem(403, "tracker-limit-reached", "This card is read-only on the current plan")
    was, was_lane, interview = item.stage, item.lane, item.interview_at
    await pipeline.settle(db, user.id, changes, current=item)
    for field, value in changes.items():
        setattr(item, field, value)
    if (item.stage, item.lane) != (was, was_lane):
        item.stage_set_by_user = True
        lane = pipeline.lane_name(await pipeline.of(db, user.id), item)
        log(db, item, "stage_change", was=was, to=item.stage, actor=actor, lane=lane)
        if item.stage == "applied" and item.applied_at is None:
            item.applied_at = await _application_day(db, item.user_id)
    item.version += 1
    await db.flush()
    if item.interview_at != interview:
        await reminders.reschedule_interview(db, item, locale)


async def advance(db: AsyncSession, item: TrackerItem, stage: str, *, actor: str) -> bool:
    """Move a card because of an event. The person's own choice of stage wins, and a card never goes back."""
    if item.stage_set_by_user or ORDER[stage] <= ORDER[item.stage]:
        return False
    was, item.stage, item.lane = item.stage, stage, None
    if item.applied_at is None:
        item.applied_at = await _application_day(db, item.user_id)
    item.version += 1
    log(db, item, "stage_change", was=was, to=stage, actor=actor)
    await db.flush()
    return True
