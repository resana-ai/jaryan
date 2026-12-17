"""Sends due reminders through Core. Run as ``python -m app.background.reminders`` for one round."""

import asyncio
import logging
from datetime import timedelta

from jaryan_common.clock import utcnow
from jaryan_common.core_client import CoreClient, CoreError, get_core_client
from jaryan_common.db import dispose, session_factory
from jaryan_common.models import Reminder, User, UserSettings
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings as app_settings

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 5
TOO_LATE = timedelta(hours=12)  # an old reminder would mislead more than help


async def _send(core: CoreClient, reminder: Reminder, user: User, locale: str) -> None:
    link = f"{app_settings.PUBLIC_WEB_URL.rstrip('/')}/tracker"
    message = reminder.message or reminder.title
    if reminder.channel == "email":
        address = (await core.user(str(user.core_user_id))).get("email")
        if not address:
            raise CoreError(404, "the person has no email in Core")
        await core.send_email(
            to=address,
            subject=reminder.title,
            body=f"{message}\n\n{link}",
            key=f"reminder-{reminder.id}",
            locale=locale,
        )
        return
    accepted = await core.notify(
        user_id=str(user.core_user_id),
        kind="reminder",
        title={"fa": reminder.title, "en": reminder.title},
        body={"fa": message, "en": message},
        link=link,
        key=f"reminder-{reminder.id}",
    )
    if not accepted:
        raise CoreError(404, "Core does not know this person as a Jaryan user")


async def send_due(sessions: async_sessionmaker[AsyncSession], core: CoreClient, *, batch: int = 100) -> int:
    """How many were really sent. A failed one is tried again in the next rounds and then marked failed."""
    sent = 0
    now = utcnow()
    async with sessions() as db:
        rows = await db.execute(
            select(Reminder, User, UserSettings)
            .join(User, User.id == Reminder.user_id)
            .outerjoin(UserSettings, UserSettings.user_id == User.id)
            .where(Reminder.sent_at.is_(None), Reminder.failed_at.is_(None), Reminder.scheduled_at <= now)
            .order_by(Reminder.scheduled_at)
            .limit(batch)
            .with_for_update(of=Reminder, skip_locked=True)
        )
        for reminder, user, settings in rows.all():
            if reminder.scheduled_at < now - TOO_LATE:
                reminder.failed_at, reminder.last_error = now, "the time had passed long before it could be sent"
                continue
            try:
                await _send(core, reminder, user, settings.locale if settings else "fa")
            except CoreError as exc:
                reminder.attempts += 1
                reminder.last_error = exc.detail[:500]
                # an outage of Core is waited out until the reminder is too late; a refusal is not repeated for ever
                if exc.status != 503 and reminder.attempts >= MAX_ATTEMPTS:
                    reminder.failed_at = now
                logger.warning("reminder %s was not sent: %s", reminder.id, exc.detail)
                continue
            reminder.sent_at, reminder.last_error = utcnow(), None
            sent += 1
        await db.commit()
    return sent


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    logger.info("%s reminders sent", await send_due(session_factory(), get_core_client()))
    await get_core_client().aclose()
    await dispose()


if __name__ == "__main__":
    asyncio.run(main())
