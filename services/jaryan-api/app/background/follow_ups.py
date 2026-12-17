"""Finds cards that wait for the person: a planned step whose hour came, or 14 days without an answer.

Each is said once: as an event with ids only, for Core and its automations, and as a reminder in the app.
"""

import uuid
from datetime import datetime, time, timedelta

from jaryan_common.clock import utcnow
from jaryan_common.models import FollowUp, Reminder, TrackerItem, User, UserSettings
from jaryan_common.outbox import about_person
from sqlalchemy import ColumnElement, and_, exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

SILENCE = timedelta(days=14)
OLD = timedelta(days=45)  # a card that rested for months is not news
LATE = timedelta(days=2)

WORDS = {
    ("planned", "fa"): ("قدم بعدی: {title}", "وقت قدم بعدی شما برای «{title}» رسید."),
    ("planned", "en"): ("Next step: {title}", "The next step you planned for “{title}” is due."),
    ("no_answer", "fa"): ("بدون پاسخ: {title}", "۱۴ روز از درخواست شما برای «{title}» گذشته است. پیام پیگیری بفرستید؟"),
    ("no_answer", "en"): ("No answer: {title}", "14 days passed since you applied for “{title}”. Send a follow-up?"),
}


def _said(reason: str, *more: ColumnElement[bool]) -> ColumnElement[bool]:
    return exists().where(FollowUp.tracker_item_id == TrackerItem.id, FollowUp.reason == reason, *more)


async def find_due(sessions: async_sessionmaker[AsyncSession], *, now: datetime | None = None, batch: int = 200) -> int:
    now = now or utcnow()
    planned = and_(
        TrackerItem.next_action_at <= now,
        TrackerItem.next_action_at > now - LATE,
        ~_said("planned", FollowUp.due_at == TrackerItem.next_action_at),
    )
    silent = and_(
        TrackerItem.stage == "applied",
        TrackerItem.applied_at <= (now - SILENCE).date(),
        TrackerItem.applied_at > (now - OLD).date(),
        TrackerItem.interview_at.is_(None),
        TrackerItem.next_action_at.is_(None),  # the person has a plan already
        ~_said("no_answer"),
    )
    async with sessions() as db:
        rows = await db.execute(
            select(TrackerItem, User, UserSettings)
            .join(User, User.id == TrackerItem.user_id)
            .outerjoin(UserSettings, UserSettings.user_id == User.id)
            .where(TrackerItem.archived_at.is_(None), User.is_active.is_(True), or_(planned, silent))
            .order_by(TrackerItem.id)
            .limit(batch)
            .with_for_update(of=TrackerItem, skip_locked=True)
        )
        found = rows.all()
        for card, user, settings in found:
            planned_at = card.next_action_at
            reason = "planned" if planned_at else "no_answer"
            due = planned_at or datetime.combine(card.applied_at, time()) + SILENCE
            db.add(FollowUp(id=uuid.uuid4(), user_id=user.id, tracker_item_id=card.id, reason=reason, due_at=due))
            about_person(db, "jaryan.card.follow_up_due", user.core_user_id, card_id=str(card.id), reason=reason)
            if settings is None or settings.comms_enabled:
                title, message = WORDS[reason, "en" if settings and settings.locale == "en" else "fa"]
                db.add(
                    Reminder(
                        user_id=user.id,
                        tracker_item_id=card.id,
                        reminder_type=f"follow_up_{reason}",
                        title=title.format(title=card.title)[:255],
                        message=message.format(title=card.title),
                        scheduled_at=now,
                        channel="in_app",
                    )
                )
        await db.commit()
        return len(found)
