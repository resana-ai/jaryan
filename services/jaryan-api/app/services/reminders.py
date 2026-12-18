"""Interview reminders, made and moved together with the interview time of a tracker card."""

from datetime import datetime, timedelta

from jaryan_common.clock import utcnow
from jaryan_common.models import Reminder, TrackerItem, User
from jaryan_common.outbox import about_person
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

HOURS = {"interview_24h": 24, "interview_2h": 2}


def wording(kind: str, title: str, company: str | None, locale: str) -> tuple[str, str]:
    """Title and message of an interview reminder."""
    if locale == "en":
        at = f" at {company}" if company else ""
        if kind == "interview_24h":
            return f"Interview tomorrow: {title}", f"Your interview for “{title}”{at} is in 24 hours."
        return f"Interview in 2 hours: {title}", f"Your interview for “{title}”{at} starts in 2 hours."
    at = f" در {company}" if company else ""
    if kind == "interview_24h":
        return f"مصاحبه فردا: {title}", f"مصاحبهٔ شما برای «{title}»{at} ۲۴ ساعت دیگر است."
    return f"مصاحبه ۲ ساعت دیگر: {title}", f"مصاحبهٔ شما برای «{title}»{at} ۲ ساعت دیگر شروع می‌شود."


def interview_reminders(item: TrackerItem, locale: str, now: datetime | None = None) -> list[Reminder]:
    """The reminders that are still ahead: an interview in five hours gets only the two-hour one."""
    if item.interview_at is None:
        return []
    now = now or utcnow()
    made = []
    for kind, hours in HOURS.items():
        due = item.interview_at - timedelta(hours=hours)
        if due <= now:
            continue
        title, message = wording(kind, item.title, item.company_name, locale)
        made.append(
            Reminder(
                user_id=item.user_id,
                tracker_item_id=item.id,
                reminder_type=kind,
                title=title[:255],
                message=message,
                scheduled_at=due,
                channel="in_app",
            )
        )
    return made


async def reschedule_interview(db: AsyncSession, item: TrackerItem, locale: str) -> None:
    """Replace the unsent interview reminders of this card, so that a moved interview is not announced twice."""
    await db.execute(
        delete(Reminder).where(
            Reminder.tracker_item_id == item.id,
            Reminder.reminder_type.in_(HOURS),
            Reminder.sent_at.is_(None),
        )
    )
    db.add_all(interview_reminders(item, locale))
    user = await db.get_one(User, item.user_id)
    state = "set" if item.interview_at else "removed"
    about_person(db, "jaryan.card.interview_changed", user.core_user_id, card_id=str(item.id), state=state)
    await db.flush()
